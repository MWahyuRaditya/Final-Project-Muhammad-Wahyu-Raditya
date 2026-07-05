import csv
import io

from celery import shared_task
from django.core.mail import send_mail

from courses.models import Course, Enrollment


@shared_task
def send_enrollment_email(enrollment_id: int):
    """Mengirim email notifikasi saat student berhasil enroll ke sebuah course."""
    enrollment = Enrollment.objects.select_related("student__user", "course").get(id=enrollment_id)
    send_mail(
        subject=f"Berhasil mendaftar: {enrollment.course.title}",
        message=f"Halo {enrollment.student.user.username}, kamu berhasil terdaftar pada course '{enrollment.course.title}'.",
        from_email=None,
        recipient_list=[enrollment.student.user.email],
    )


@shared_task
def generate_certificate(enrollment_id: int):
    """Generate sertifikat (teks) saat student menyelesaikan seluruh lesson di sebuah course."""
    enrollment = Enrollment.objects.select_related("student__user", "course").get(id=enrollment_id)
    certificate_text = (
        f"CERTIFICATE OF COMPLETION\n"
        f"{enrollment.student.user.get_full_name() or enrollment.student.user.username}\n"
        f"has completed the course: {enrollment.course.title}"
    )
    return certificate_text


@shared_task
def update_course_statistics():
    """Task terjadwal: memperbarui jumlah enrollment tiap course (dipanggil Celery Beat)."""
    for course in Course.objects.all():
        course.enrollment_count = course.enrollments.count()
        course.save(update_fields=["enrollment_count"])


@shared_task
def export_course_report(course_id: int):
    """Generate laporan CSV berisi daftar student & tanggal enroll pada sebuah course (async)."""
    course = Course.objects.get(id=course_id)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["student", "enrolled_at"])
    for enrollment in course.enrollments.select_related("student__user"):
        writer.writerow([enrollment.student.user.username, enrollment.enrolled_at])
    return buffer.getvalue()