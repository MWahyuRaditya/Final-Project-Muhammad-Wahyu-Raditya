# Final Project Report — Simple LMS Extended Backend

## Identitas
- Nama: Muhammad Wahyu Raditya
- NIM: A11.2023.14948
- Kelas: A11.4618
- URL Repository: https://github.com/MWahyuRaditya/Final-Project-Muhammad-Wahyu-Raditya

## Deskripsi Project
Simple LMS (Learning Management System) berbasis Django Ninja REST API dengan PostgreSQL sebagai database utama. Project ini merupakan kelanjutan dari progress semester sebelumnya yang sudah dilengkapi Redis (caching & rate limiting), MongoDB (activity log & learning analytics), dan Celery+RabbitMQ (asynchronous task processing). Pada final project ini, ditambahkan modul **Assessment & Certificate** (quiz, scoring otomatis, attempt limit, dan penerbitan sertifikat) sebagai fitur tambahan utama, beserta penyelesaian beberapa gap fondasi (endpoint Lesson, environment-based configuration, seed data demo).

## Fitur Dasar yang Sudah Berjalan
- Authentication JWT (register, login, refresh dengan rotation & blacklist, endpoint `me`)
- Role-based access control: admin, instructor, student
- Course CRUD (create/update oleh instructor pemilik, delete oleh admin, list & detail public dengan cache Redis)
- Lesson CRUD (create/update/delete oleh instructor pemilik course, list & detail public)
- Enrollment (student mendaftar course) & Progress tracking (per lesson)
- Swagger/OpenAPI docs di `/api/docs`
- Infrastruktur pendukung dari progress sebelumnya (tetap berjalan, tidak diklaim sebagai poin fitur tambahan final project ini): Redis cache-aside + invalidation + rate limiting, MongoDB activity log & learning analytics, Celery async task (email notifikasi, scheduled statistik, export report)

## Fitur Tambahan yang Dipilih

| No | Fitur | Kategori | Poin | Status |
|----|-------|----------|------|--------|
| 1 | Quiz dan question bank | Assessment & Certificate | 15 | Selesai |
| 2 | Submit quiz dan scoring otomatis | Assessment & Certificate | 15 | Selesai |
| 3 | Attempt limit, passing grade, riwayat | Assessment & Certificate | 15 | Selesai |
| 4 | Certificate generation | Assessment & Certificate | 15 | Selesai |

Total nominal 60 poin, dihitung maksimal 50 poin sesuai ketentuan rubrik.

## Penjelasan Implementasi
Instructor membuat `Quiz` pada sebuah course beserta `Question` dan `Choice` (pilihan ganda). Student yang sudah enroll dapat melihat quiz (tanpa kunci jawaban) dan mengirim jawaban lewat `POST /api/quizzes/{id}/attempts`. Sistem menghitung skor otomatis berdasarkan jumlah jawaban benar dibagi total soal, membandingkannya dengan `passing_grade` quiz untuk menentukan status lulus, dan membatasi jumlah percobaan sesuai `max_attempts`. Setiap attempt tersimpan sebagai riwayat (`QuizAttempt` + `AttemptAnswer`) yang bisa dilihat kembali oleh student.

Sertifikat (`Certificate`, kode unik UUID) diterbitkan otomatis lewat Celery task begitu seluruh syarat kelulusan terpenuhi: semua lesson pada course selesai **dan** (jika course memiliki quiz) student sudah lulus passing grade di setiap quiz course tersebut. Logic ini disatukan dalam helper `courses/services.py` (`is_course_completed`, `check_and_generate_certificate`) yang dipanggil dari dua titik trigger: penyelesaian lesson (`mark_progress`) dan submit quiz (`submit_attempt`) — sehingga sertifikat tetap konsisten diterbitkan dari jalur manapun yang menyelesaikan syarat terakhir. Sertifikat dapat dilihat pemiliknya lewat `GET /api/enrollments/{id}/certificate`, dan diverifikasi publik (tanpa login) lewat `GET /api/certificates/verify/{code}`.

## Cara Menjalankan Project
```bash
git clone https://github.com/MWahyuRaditya/Final-Project-Muhammad-Wahyu-Raditya
cd Final-Project-Muhammad-Wahyu-Raditya
cp .env.example .env
docker compose up --build
docker compose run --rm web python manage.py migrate
docker compose run --rm web python manage.py seed_demo_data