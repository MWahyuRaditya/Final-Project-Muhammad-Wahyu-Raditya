from courses.models import Progress, Quiz, QuizAttempt


def is_course_completed(enrollment) -> bool:
    """Cek apakah student sudah menyelesaikan seluruh syarat kelulusan sebuah course:
    semua lesson selesai, dan (kalau course punya quiz) lulus passing grade di semua quiz-nya."""
    total = enrollment.course.lessons.count()
    done = Progress.objects.filter(enrollment=enrollment, is_completed=True).count()
    if total == 0 or done < total:
        return False

    for quiz in Quiz.objects.filter(course=enrollment.course):
        has_passed = QuizAttempt.objects.filter(
            quiz=quiz, student=enrollment.student, passed=True
        ).exists()
        if not has_passed:
            return False

    return True


def check_and_generate_certificate(enrollment):
    """Trigger pembuatan sertifikat (async lewat Celery) kalau course sudah selesai
    dan sertifikat belum pernah diterbitkan untuk enrollment ini."""
    if is_course_completed(enrollment) and not hasattr(enrollment, "certificate"):
        from courses.tasks import generate_certificate
        generate_certificate.delay(enrollment.id)