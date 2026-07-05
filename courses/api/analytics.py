from ninja import Router

from courses import mongo_service
from courses.permissions import jwt_auth

router = Router(tags=["Analytics"], auth=jwt_auth)


@router.get("/popular-courses")
def popular_courses(request, limit: int = 5):
    """Daftar course paling banyak dilihat (aggregation dari activity_logs)."""
    return mongo_service.get_popular_courses(limit=limit)


@router.get("/my-activity")
def my_activity(request):
    """Ringkasan jumlah aktivitas milik user yang login, per jenis aksi."""
    return mongo_service.get_user_activity_summary(user_id=request.auth.id)


@router.get("/courses/{course_id}/completion-report")
def course_completion_report(request, course_id: int):
    """Rata-rata completion percentage semua student pada suatu course."""
    return mongo_service.get_course_completion_report(course_id=course_id)

from courses.tasks import export_course_report

@router.post("/courses/{course_id}/export")
def trigger_course_export(request, course_id: int):
    """Memicu generate laporan CSV course secara asynchronous."""
    task = export_course_report.delay(course_id)
    return {"task_id": task.id, "status": "queued"}