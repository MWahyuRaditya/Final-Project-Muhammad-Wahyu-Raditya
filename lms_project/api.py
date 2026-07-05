from ninja import NinjaAPI

from courses.api.auth import router as auth_router
from courses.api.courses import router as courses_router
from courses.api.enrollments import router as enrollments_router
from courses.api.analytics import router as analytics_router

api = NinjaAPI(
    title="Simple LMS API",
    version="1.0.0",
    description="REST API untuk Simple LMS dengan JWT authentication dan role-based authorization.",
)

api.add_router("/auth", auth_router)
api.add_router("/courses", courses_router)
api.add_router("/enrollments", enrollments_router)
api.add_router("/analytics", analytics_router)