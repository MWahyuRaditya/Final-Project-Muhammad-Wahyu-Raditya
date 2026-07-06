from typing import List

from django.db import transaction
from django.shortcuts import get_object_or_404
from ninja import Router
from ninja.errors import HttpError

from courses import mongo_service, services
from courses.models import Choice, Enrollment, Question, Quiz, QuizAttempt
from courses.permissions import is_instructor, is_student, jwt_auth
from courses.schemas import (
    QuestionIn,
    QuizAttemptDetailOut,
    QuizAttemptOut,
    QuizDetailOut,
    QuizIn,
    QuizOut,
    QuizSubmitIn,
)

course_quiz_router = Router(tags=["Quizzes"], auth=jwt_auth)
quiz_router = Router(tags=["Quizzes"], auth=jwt_auth)


def _get_owned_course_or_403(course_id, profile):
    from courses.models import Course
    course = get_object_or_404(Course, id=course_id)
    if course.instructor_id != profile.id:
        raise HttpError(403, "Hanya pemilik course yang dapat mengelola quiz ini.")
    return course


def _get_owned_quiz_or_403(quiz_id, profile):
    quiz = get_object_or_404(Quiz.objects.select_related("course"), id=quiz_id)
    if quiz.course.instructor_id != profile.id:
        raise HttpError(403, "Hanya pemilik course yang dapat mengelola quiz ini.")
    return quiz


def _get_enrolled_quiz_or_403(quiz_id, profile):
    quiz = get_object_or_404(Quiz.objects.select_related("course"), id=quiz_id)
    if not Enrollment.objects.filter(student=profile, course=quiz.course).exists():
        raise HttpError(403, "Anda belum terdaftar pada course ini.")
    return quiz


# ==========================================
# /courses/{course_id}/quizzes
# ==========================================
@course_quiz_router.post("/{course_id}/quizzes", response={201: QuizOut})
@is_instructor
def create_quiz(request, course_id: int, data: QuizIn):
    """Membuat quiz baru pada sebuah course. Hanya instructor pemilik course."""
    profile = request.auth.profile
    course = _get_owned_course_or_403(course_id, profile)
    quiz = Quiz.objects.create(
        course=course,
        title=data.title,
        passing_grade=data.passing_grade,
        max_attempts=data.max_attempts,
    )
    return 201, quiz


@course_quiz_router.get("/{course_id}/quizzes", response=List[QuizOut])
def list_quizzes(request, course_id: int):
    """List quiz milik sebuah course. Bisa diakses instructor pemilik course atau student yang enroll."""
    from courses.models import Course
    profile = getattr(request.auth, "profile", None)
    course = get_object_or_404(Course, id=course_id)
    is_owner = profile is not None and course.instructor_id == profile.id
    is_enrolled = profile is not None and Enrollment.objects.filter(student=profile, course=course).exists()
    if not (is_owner or is_enrolled):
        raise HttpError(403, "Anda tidak memiliki akses ke quiz course ini.")
    return Quiz.objects.filter(course=course)


# ==========================================
# /quizzes/{quiz_id}/...
# ==========================================
@quiz_router.post("/{quiz_id}/questions", response={201: dict})
@is_instructor
def add_question(request, quiz_id: int, data: QuestionIn):
    """Menambahkan soal pilihan ganda ke sebuah quiz. Hanya instructor pemilik course."""
    profile = request.auth.profile
    quiz = _get_owned_quiz_or_403(quiz_id, profile)
    order = data.order if data.order is not None else quiz.questions.count() + 1
    with transaction.atomic():
        question = Question.objects.create(quiz=quiz, text=data.text, order=order)
        Choice.objects.bulk_create([
            Choice(question=question, text=c.text, is_correct=c.is_correct)
            for c in data.choices
        ])
    return 201, {"id": question.id, "quiz_id": quiz.id, "order": question.order}


@quiz_router.get("/{quiz_id}", response=QuizDetailOut)
@is_student
def get_quiz_detail(request, quiz_id: int):
    """Detail quiz beserta soal & pilihan jawaban (tanpa kunci jawaban) untuk student yang enroll."""
    profile = request.auth.profile
    quiz = _get_enrolled_quiz_or_403(quiz_id, profile)
    return Quiz.objects.prefetch_related("questions__choices").get(id=quiz.id)


@quiz_router.delete("/{quiz_id}", response={204: None})
@is_instructor
def delete_quiz(request, quiz_id: int):
    """Menghapus quiz. Hanya instructor pemilik course."""
    profile = request.auth.profile
    quiz = _get_owned_quiz_or_403(quiz_id, profile)
    quiz.delete()
    return 204, None


@quiz_router.post("/{quiz_id}/attempts", response={201: QuizAttemptOut})
@is_student
def submit_attempt(request, quiz_id: int, data: QuizSubmitIn):
    """Student mengumpulkan jawaban quiz. Skor dihitung otomatis, dibatasi max_attempts."""
    profile = request.auth.profile
    quiz = _get_enrolled_quiz_or_403(quiz_id, profile)

    questions = list(quiz.questions.prefetch_related("choices"))
    total_questions = len(questions)
    if total_questions == 0:
        raise HttpError(422, "Quiz ini belum memiliki soal.")

    existing_attempts = QuizAttempt.objects.filter(quiz=quiz, student=profile).count()
    if existing_attempts >= quiz.max_attempts:
        raise HttpError(422, "Batas percobaan quiz telah tercapai.")

    answers_by_question = {a.question_id: a.choice_id for a in data.answers}

    with transaction.atomic():
        attempt = QuizAttempt.objects.create(
            quiz=quiz, student=profile, attempt_number=existing_attempts + 1,
        )
        correct_count = 0
        for question in questions:
            choice_id = answers_by_question.get(question.id)
            selected_choice = None
            is_correct = False
            if choice_id is not None:
                selected_choice = next((c for c in question.choices.all() if c.id == choice_id), None)
                if selected_choice is None:
                    raise HttpError(422, f"Pilihan jawaban tidak valid untuk soal {question.id}.")
                is_correct = selected_choice.is_correct
            if is_correct:
                correct_count += 1
            from courses.models import AttemptAnswer
            AttemptAnswer.objects.create(
                attempt=attempt, question=question,
                selected_choice=selected_choice, is_correct=is_correct,
            )

        score = round((correct_count / total_questions) * 100)
        attempt.score = score
        attempt.passed = score >= quiz.passing_grade
        attempt.save(update_fields=["score", "passed"])

    mongo_service.log_activity(
        user_id=request.auth.id, action="submit_quiz_attempt",
        course_id=quiz.course_id, metadata={"quiz_id": quiz.id, "score": score, "passed": attempt.passed},
    )

    enrollment = get_object_or_404(Enrollment, student=profile, course=quiz.course)
    services.check_and_generate_certificate(enrollment)

    return 201, attempt


@quiz_router.get("/{quiz_id}/attempts", response=List[QuizAttemptOut])
@is_student
def list_my_attempts(request, quiz_id: int):
    """Riwayat attempt milik student yang login untuk sebuah quiz."""
    profile = request.auth.profile
    quiz = _get_enrolled_quiz_or_403(quiz_id, profile)
    return QuizAttempt.objects.filter(quiz=quiz, student=profile)


@quiz_router.get("/{quiz_id}/attempts/{attempt_id}", response=QuizAttemptDetailOut)
@is_student
def get_attempt_detail(request, quiz_id: int, attempt_id: int):
    """Detail 1 attempt (termasuk jawaban benar/salah per soal). Hanya milik sendiri."""
    profile = request.auth.profile
    attempt = get_object_or_404(
        QuizAttempt.objects.prefetch_related("answers"),
        id=attempt_id, quiz_id=quiz_id, student=profile,
    )
    return {
        "id": attempt.id,
        "quiz_id": attempt.quiz_id,
        "attempt_number": attempt.attempt_number,
        "score": attempt.score,
        "passed": attempt.passed,
        "submitted_at": attempt.submitted_at,
        "answers": [
            {
                "question_id": a.question_id,
                "selected_choice_id": a.selected_choice_id,
                "is_correct": a.is_correct,
            }
            for a in attempt.answers.all()
        ],
    }