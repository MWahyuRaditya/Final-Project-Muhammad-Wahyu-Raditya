from ninja import NinjaAPI

from courses.api.auth import router as auth_router
from courses.api.courses import router as courses_router
from courses.api.enrollments import router as enrollments_router
from courses.api.analytics import router as analytics_router
from courses.api.quizzes import course_quiz_router, quiz_router
from courses.api.certificates import certificate_router
from courses.api.lessons import course_lesson_router, lesson_router

api = NinjaAPI(
    title="Simple LMS API",
    version="1.0.0",
    description="REST API untuk Simple LMS dengan JWT authentication dan role-based authorization.",
)

api.add_router("/auth", auth_router)
api.add_router("/courses", courses_router)
api.add_router("/courses", course_quiz_router)
api.add_router("/courses", course_lesson_router)
api.add_router("/lessons", lesson_router)
api.add_router("/enrollments", enrollments_router)
api.add_router("/analytics", analytics_router)
api.add_router("/quizzes", quiz_router)
api.add_router("/certificates", certificate_router)