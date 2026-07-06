from datetime import datetime
from typing import Optional

from ninja import Schema
from pydantic import EmailStr, Field, field_validator


# ==========================================
# AUTHENTICATION
# ==========================================
class RegisterSchema(Schema):
    username: str = Field(..., min_length=3, max_length=150)
    email: EmailStr
    password: str
    role: str = "student"

    @field_validator("role")
    @classmethod
    def validate_role(cls, value):
        if value not in ("student", "instructor"):
            raise ValueError("Role hanya boleh 'student' atau 'instructor'.")
        return value

    @field_validator("password")
    @classmethod
    def validate_password_length(cls, value):
        if len(value) < 8:
            raise ValueError("Password minimal 8 karakter.")
        return value


class LoginSchema(Schema):
    username: str
    password: str


class TokenOut(Schema):
    access: str
    refresh: str


class RefreshTokenSchema(Schema):
    refresh: str


class AccessTokenOut(Schema):
    access: str


class UserOut(Schema):
    id: int
    username: str
    email: str
    role: str

    @staticmethod
    def resolve_role(obj):
        profile = getattr(obj, "profile", None)
        return profile.role if profile else None


class UpdateProfileSchema(Schema):
    email: Optional[EmailStr] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None


# ==========================================
# COURSES
# ==========================================
class CategoryOut(Schema):
    id: int
    name: str
    slug: str


class InstructorOut(Schema):
    id: int
    username: str


class CourseIn(Schema):
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=10)
    category_id: Optional[int] = None


class CourseUpdateIn(Schema):
    title: Optional[str] = Field(None, min_length=3, max_length=200)
    description: Optional[str] = Field(None, min_length=10)
    category_id: Optional[int] = None


class CourseOut(Schema):
    id: int
    title: str
    description: str
    instructor: InstructorOut
    category: Optional[CategoryOut] = None
    total_lessons: int = 0
    created_at: datetime

    @staticmethod
    def resolve_instructor(obj):
        return obj.instructor.user

    @staticmethod
    def resolve_total_lessons(obj):
        total = getattr(obj, "total_lessons", None)
        return total if total is not None else len(obj.lessons.all())

class LessonIn(Schema):
    title: str = Field(..., min_length=3, max_length=200)
    content: str = Field(..., min_length=1)
    order: Optional[int] = None


class LessonUpdateIn(Schema):
    title: Optional[str] = Field(None, min_length=3, max_length=200)
    content: Optional[str] = Field(None, min_length=1)
    order: Optional[int] = None


class LessonOut(Schema):
    id: int
    course_id: int
    title: str
    content: str
    order: int


# ==========================================
# ENROLLMENTS
# ==========================================
class EnrollmentIn(Schema):
    course_id: int


class EnrollmentOut(Schema):
    id: int
    course: CourseOut
    enrolled_at: datetime


class ProgressIn(Schema):
    lesson_id: int
    is_completed: bool = True


class ProgressOut(Schema):
    id: int
    lesson_id: int
    is_completed: bool

# ==========================================
# QUIZZES & CERTIFICATES
# ==========================================
class QuizIn(Schema):
    title: str = Field(..., min_length=3, max_length=200)
    passing_grade: int = Field(60, ge=0, le=100)
    max_attempts: int = Field(3, ge=1)


class QuizOut(Schema):
    id: int
    title: str
    course_id: int
    passing_grade: int
    max_attempts: int
    total_questions: int = 0

    @staticmethod
    def resolve_total_questions(obj):
        return obj.questions.count()


class ChoiceIn(Schema):
    text: str = Field(..., min_length=1, max_length=255)
    is_correct: bool = False


class QuestionIn(Schema):
    text: str = Field(..., min_length=3)
    order: Optional[int] = None
    choices: list[ChoiceIn]

    @field_validator("choices")
    @classmethod
    def validate_choices(cls, value):
        if len(value) < 2:
            raise ValueError("Soal minimal harus punya 2 pilihan jawaban.")
        if sum(1 for c in value if c.is_correct) != 1:
            raise ValueError("Soal harus punya tepat 1 jawaban benar.")
        return value


class ChoiceStudentOut(Schema):
    id: int
    text: str


class QuestionStudentOut(Schema):
    id: int
    text: str
    order: int
    choices: list[ChoiceStudentOut]


class QuizDetailOut(Schema):
    id: int
    title: str
    passing_grade: int
    max_attempts: int
    questions: list[QuestionStudentOut]


class AnswerIn(Schema):
    question_id: int
    choice_id: Optional[int] = None


class QuizSubmitIn(Schema):
    answers: list[AnswerIn]


class AttemptAnswerOut(Schema):
    question_id: int
    selected_choice_id: Optional[int] = None
    is_correct: bool


class QuizAttemptOut(Schema):
    id: int
    quiz_id: int
    attempt_number: int
    score: int
    passed: bool
    submitted_at: datetime


class QuizAttemptDetailOut(Schema):
    id: int
    quiz_id: int
    attempt_number: int
    score: int
    passed: bool
    submitted_at: datetime
    answers: list[AttemptAnswerOut]


class CertificateOut(Schema):
    id: int
    code: str
    issued_at: datetime
    course_title: str

    @staticmethod
    def resolve_code(obj):
        return str(obj.code)

    @staticmethod
    def resolve_course_title(obj):
        return obj.enrollment.course.title