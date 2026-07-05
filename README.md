# Progress-4-Simple-LMS-Advanced-Features-Integration

REST API LMS berbasis Django Ninja dengan integrasi Redis (caching & rate limiting), MongoDB (activity log & learning analytics), dan Celery + RabbitMQ (asynchronous tasks).

## Arsitektur

```mermaid
flowchart LR
    Client((Client))

    subgraph Django
        Web[web: Django Ninja API]
    end

    subgraph Datastores
        PG[(PostgreSQL)]
        Redis[(Redis)]
        Mongo[(MongoDB)]
    end

    subgraph Async
        RMQ[[RabbitMQ]]
        Worker[celery-worker]
        Beat[celery-beat]
        Flower[flower :5555]
    end

    Client -->|HTTP| Web
    Web -->|ORM| PG
    Web -->|cache-aside & rate limit| Redis
    Web -->|activity log & analytics| Mongo
    Web -->|.delay / apply_async| RMQ
    RMQ --> Worker
    Beat -->|scheduled tasks| RMQ
    Worker --> PG
    Worker --> Mongo
    Worker -->|task result| Redis
    Flower -.monitors.-> Worker
    Flower -.monitors.-> RMQ
```

## Services (Docker Compose)

| Service | Peran | Port |
|---|---|---|
| `web` | Django Ninja API | 8000 |
| `db` | PostgreSQL (data utama: course, enrollment, progress) | 5432 |
| `redis` | Cache & rate limiting | 6379 |
| `mongodb` | Activity log & learning analytics | 27017 |
| `rabbitmq` | Message broker untuk Celery | 5672 (AMQP), 15672 (management UI) |
| `celery-worker` | Menjalankan task async | - |
| `celery-beat` | Scheduler task terjadwal | - |
| `flower` | Dashboard monitoring Celery | 5555 |

## Menjalankan Project

```bash
docker compose up --build
```

Migration (kalau ada perubahan model):
```bash
docker compose run --rm web python manage.py makemigrations courses
docker compose run --rm web python manage.py migrate
```

## Strategi Caching (Redis)

- **Cache-Aside** pada `GET /api/courses` dan `GET /api/courses/{id}`: cek Redis dulu, kalau miss baru query PostgreSQL, lalu simpan ke cache dengan `timeout=300` detik.
- **Write-Through Invalidation**: setiap `POST`/`PATCH`/`DELETE` pada course menghapus key cache terkait (`courses_list`, `course_detail:{id}`) supaya data yang di-serve tetap konsisten dengan database.
- **Rate Limiting**: `RateLimitMiddleware` ([courses/middleware.py](courses/middleware.py)) membatasi setiap IP maksimal **60 request/menit**, menggunakan Redis sebagai counter dengan window per menit (`ratelimit:{ip}:{window}`).

### Redis CLI — command berguna untuk debugging

```bash
# Lihat semua key cache milik LMS
docker exec -it $(docker ps -qf "name=redis") redis-cli KEYS "simple_lms:*"

# Lihat isi cache list course
docker exec -it $(docker ps -qf "name=redis") redis-cli GET "simple_lms:courses_list"

# Cek sisa waktu hidup (TTL) sebuah key
docker exec -it $(docker ps -qf "name=redis") redis-cli TTL "simple_lms:course_detail:1"

# Hapus manual sebuah key (untuk testing invalidation)
docker exec -it $(docker ps -qf "name=redis") redis-cli DEL "simple_lms:course_detail:1"

# Pantau semua command masuk secara real-time
docker exec -it $(docker ps -qf "name=redis") redis-cli MONITOR
```

## MongoDB — Activity Log & Learning Analytics

- **`activity_logs`** — mencatat setiap event mentah (`view_course`, `enroll_course`, `complete_lesson`) lewat `mongo_service.log_activity()`. Dilengkapi compound index `{user_id, timestamp}` dan TTL index (90 hari) agar log lama otomatis terhapus.
- **`learning_analytics`** — ringkasan progres belajar per (`user_id`, `course_id`), di-upsert setiap kali progress lesson berubah lewat `mongo_service.update_learning_analytics()`.
- Aggregation query untuk reports: `get_popular_courses`, `get_user_activity_summary`, `get_course_completion_report` — di-expose lewat `/api/analytics/*`.

## Celery — Task Flow

| Task | Trigger | Tipe |
|---|---|---|
| `send_enrollment_email` | `POST /api/enrollments` (saat student enroll) | Async, sekali |
| `generate_certificate` | Otomatis saat semua lesson di course selesai (`mark_progress`) | Async, sekali |
| `update_course_statistics` | Celery Beat (`crontab(minute=0)`, tiap jam) | Terjadwal |
| `export_course_report` | `POST /api/analytics/courses/{id}/export` | Async, dipicu manual |

Alur: **`web`** mengirim task ke **`rabbitmq`** (broker) → **`celery-worker`** mengambil & mengeksekusi task → hasil/status disimpan ke **`redis`** (`CELERY_RESULT_BACKEND`). **`celery-beat`** mengirim task terjadwal ke broker yang sama secara berkala.

## Monitoring

- **Flower** (`http://localhost:5555`) — status worker, jumlah task Active/Succeeded/Failed, real-time.
- **RabbitMQ Management UI** (`http://localhost:15672`, login `admin`/`password123`) — queue depth, message rate, koneksi consumer.