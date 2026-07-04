from typing import List, Optional

from django.shortcuts import get_object_or_404
from ninja import Router
from ninja.errors import HttpError
from ninja.pagination import PageNumberPagination, paginate

from courses.models import Category, Course
from courses.permissions import is_admin, is_instructor, jwt_auth
from courses.schemas import CourseIn, CourseOut, CourseUpdateIn

router = Router(tags=["Courses"])


@router.get("", response=List[CourseOut])
@paginate(PageNumberPagination, page_size=10)
def list_courses(request, category: Optional[int] = None, search: Optional[str] = None):
    """List semua course (public), mendukung pagination, filter kategori, dan pencarian judul."""
    qs = Course.objects.for_listing()
    if category:
        qs = qs.filter(category_id=category)
    if search:
        qs = qs.filter(title__icontains=search)
    return qs


@router.get("/{course_id}", response=CourseOut)
def get_course(request, course_id: int):
    """Detail satu course (public)."""
    return get_object_or_404(Course.objects.for_listing(), id=course_id)


@router.post("", response={201: CourseOut}, auth=jwt_auth)
@is_instructor
def create_course(request, data: CourseIn):
    """Membuat course baru. Hanya user dengan role instructor."""
    category = get_object_or_404(Category, id=data.category_id) if data.category_id else None
    course = Course.objects.create(
        title=data.title,
        description=data.description,
        instructor=request.auth.profile,
        category=category,
    )
    return 201, Course.objects.for_listing().get(id=course.id)


@router.patch("/{course_id}", response=CourseOut, auth=jwt_auth)
def update_course(request, course_id: int, data: CourseUpdateIn):
    """Mengubah course. Hanya instructor pemilik course tersebut."""
    course = get_object_or_404(Course, id=course_id)
    profile = getattr(request.auth, "profile", None)
    if profile is None or course.instructor_id != profile.id:
        raise HttpError(403, "Hanya pemilik course yang dapat mengubah data ini.")

    if data.title is not None:
        course.title = data.title
    if data.description is not None:
        course.description = data.description
    if data.category_id is not None:
        course.category = get_object_or_404(Category, id=data.category_id)
    course.save()
    return Course.objects.for_listing().get(id=course.id)


@router.delete("/{course_id}", response={204: None}, auth=jwt_auth)
@is_admin
def delete_course(request, course_id: int):
    """Menghapus course. Hanya user dengan role admin."""
    course = get_object_or_404(Course, id=course_id)
    course.delete()
    return 204, None
