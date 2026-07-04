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
