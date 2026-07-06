from typing import List

from django.shortcuts import get_object_or_404
from ninja import Router
from ninja.errors import HttpError

from courses import mongo_service, services
from courses.models import Course, Enrollment, Lesson, Progress
from courses.permissions import is_student, jwt_auth
from courses.schemas import CertificateOut, EnrollmentIn, EnrollmentOut, ProgressIn, ProgressOut
from courses.tasks import send_enrollment_email

router = Router(tags=["Enrollments"], auth=jwt_auth)


@router.post("", response={201: EnrollmentOut})
@is_student
def enroll_course(request, data: EnrollmentIn):
    """Mendaftarkan student yang login ke sebuah course."""
    profile = request.auth.profile
    course = get_object_or_404(Course, id=data.course_id)
    if Enrollment.objects.filter(student=profile, course=course).exists():
        raise HttpError(422, "Anda sudah terdaftar pada kursus ini.")
    enrollment = Enrollment.objects.create(student=profile, course=course)
    send_enrollment_email.delay(enrollment.id)
    mongo_service.log_activity(user_id=request.auth.id, action="enroll_course", course_id=course.id)
    return 201, Enrollment.objects.for_student_dashboard().get(id=enrollment.id)


@router.get("/my-courses", response=List[EnrollmentOut])
@is_student
def my_courses(request):
    """Daftar course yang sudah diikuti oleh student yang login."""
    profile = request.auth.profile
    return Enrollment.objects.for_student_dashboard().filter(student=profile)


@router.post("/{enrollment_id}/progress", response=ProgressOut)
@is_student
def mark_progress(request, enrollment_id: int, data: ProgressIn):
    """Menandai progres pengerjaan lesson pada suatu enrollment milik student yang login."""
    profile = request.auth.profile
    enrollment = get_object_or_404(Enrollment, id=enrollment_id, student=profile)
    lesson = get_object_or_404(Lesson, id=data.lesson_id, course=enrollment.course)
    progress, _ = Progress.objects.update_or_create(
        enrollment=enrollment,
        lesson=lesson,
        defaults={"is_completed": data.is_completed},
    )
    if data.is_completed:
        mongo_service.log_activity(
            user_id=request.auth.id,
            action="complete_lesson",
            course_id=enrollment.course_id,
            metadata={"lesson_id": lesson.id},
        )
    total_lessons = enrollment.course.lessons.count()
    lessons_completed = Progress.objects.filter(enrollment=enrollment, is_completed=True).count()
    mongo_service.update_learning_analytics(
        user_id=request.auth.id,
        course_id=enrollment.course_id,
        lessons_completed=lessons_completed,
        total_lessons=total_lessons,
    )
    services.check_and_generate_certificate(enrollment)
    return progress

@router.get("/{enrollment_id}/certificate", response=CertificateOut)
@is_student
def get_certificate(request, enrollment_id: int):
    """Melihat sertifikat milik sendiri untuk sebuah enrollment, kalau sudah terbit."""
    profile = request.auth.profile
    enrollment = get_object_or_404(Enrollment, id=enrollment_id, student=profile)
    if not hasattr(enrollment, "certificate"):
        raise HttpError(404, "Sertifikat belum tersedia untuk course ini.")
    return enrollment.certificate