from typing import List

from django.core.cache import cache
from django.shortcuts import get_object_or_404
from ninja import Router
from ninja.errors import HttpError

from courses.models import Course, Lesson
from courses.permissions import is_instructor, jwt_auth
from courses.schemas import LessonIn, LessonOut, LessonUpdateIn

course_lesson_router = Router(tags=["Lessons"])
lesson_router = Router(tags=["Lessons"])


def _get_owned_course_or_403(course_id, profile):
    course = get_object_or_404(Course, id=course_id)
    if profile is None or course.instructor_id != profile.id:
        raise HttpError(403, "Hanya pemilik course yang dapat mengelola lesson ini.")
    return course


def _invalidate_course_cache(course_id):
    cache.delete("courses_list")
    cache.delete(f"course_detail:{course_id}")


@course_lesson_router.get("/{course_id}/lessons", response=List[LessonOut])
def list_lessons(request, course_id: int):
    """List semua lesson pada sebuah course (public)."""
    get_object_or_404(Course, id=course_id)
    return Lesson.objects.filter(course_id=course_id)


@course_lesson_router.post("/{course_id}/lessons", response={201: LessonOut}, auth=jwt_auth)
@is_instructor
def create_lesson(request, course_id: int, data: LessonIn):
    """Membuat lesson baru pada sebuah course. Hanya instructor pemilik course."""
    profile = request.auth.profile
    course = _get_owned_course_or_403(course_id, profile)
    order = data.order if data.order is not None else course.lessons.count() + 1
    lesson = Lesson.objects.create(course=course, title=data.title, content=data.content, order=order)
    _invalidate_course_cache(course_id)
    return 201, lesson


@lesson_router.get("/{lesson_id}", response=LessonOut)
def get_lesson(request, lesson_id: int):
    """Detail satu lesson (public)."""
    return get_object_or_404(Lesson, id=lesson_id)


@lesson_router.patch("/{lesson_id}", response=LessonOut, auth=jwt_auth)
@is_instructor
def update_lesson(request, lesson_id: int, data: LessonUpdateIn):
    """Mengubah lesson. Hanya instructor pemilik course dari lesson tersebut."""
    profile = request.auth.profile
    lesson = get_object_or_404(Lesson, id=lesson_id)
    if lesson.course.instructor_id != profile.id:
        raise HttpError(403, "Hanya pemilik course yang dapat mengubah lesson ini.")
    if data.title is not None:
        lesson.title = data.title
    if data.content is not None:
        lesson.content = data.content
    if data.order is not None:
        lesson.order = data.order
    lesson.save()
    _invalidate_course_cache(lesson.course_id)
    return lesson


@lesson_router.delete("/{lesson_id}", response={204: None}, auth=jwt_auth)
@is_instructor
def delete_lesson(request, lesson_id: int):
    """Menghapus lesson. Hanya instructor pemilik course dari lesson tersebut."""
    profile = request.auth.profile
    lesson = get_object_or_404(Lesson, id=lesson_id)
    if lesson.course.instructor_id != profile.id:
        raise HttpError(403, "Hanya pemilik course yang dapat menghapus lesson ini.")
    course_id = lesson.course_id
    lesson.delete()
    _invalidate_course_cache(course_id)
    return 204, None