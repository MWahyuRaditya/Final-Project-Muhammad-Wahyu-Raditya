from functools import wraps

from django.contrib.auth.models import User
from ninja.errors import HttpError
from ninja.security import HttpBearer
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken


class JWTAuth(HttpBearer):
    """Memvalidasi JWT access token yang dikirim lewat header Authorization: Bearer <token>."""

    def authenticate(self, request, token):
        try:
            access_token = AccessToken(token)
            user = User.objects.select_related("profile").get(id=access_token["user_id"])
        except (TokenError, User.DoesNotExist, KeyError):
            return None
        return user


jwt_auth = JWTAuth()


def role_required(*roles):
    """Decorator RBAC: hanya user dengan role tertentu yang boleh mengakses endpoint."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            profile = getattr(request.auth, "profile", None)
            if profile is None or profile.role not in roles:
                raise HttpError(403, "Anda tidak memiliki akses untuk melakukan aksi ini.")
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


is_admin = role_required("admin")
is_instructor = role_required("instructor")
is_student = role_required("student")
