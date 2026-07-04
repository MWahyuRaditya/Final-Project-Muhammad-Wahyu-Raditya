from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from ninja import Router
from ninja.errors import HttpError
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from courses.models import Profile
from courses.permissions import jwt_auth
from courses.schemas import (
    AccessTokenOut,
    LoginSchema,
    RefreshTokenSchema,
    RegisterSchema,
    TokenOut,
    UpdateProfileSchema,
    UserOut,
)

router = Router(tags=["Authentication"])


@router.post("/register", response={201: UserOut})
def register(request, data: RegisterSchema):
    """Mendaftarkan user baru sebagai student atau instructor."""
    if User.objects.filter(username=data.username).exists():
        raise HttpError(422, "Username sudah digunakan.")
    if User.objects.filter(email=data.email).exists():
        raise HttpError(422, "Email sudah digunakan.")

    try:
        validate_password(data.password)
    except DjangoValidationError as exc:
        raise HttpError(422, " ".join(exc.messages))

    user = User.objects.create_user(
        username=data.username, email=data.email, password=data.password
    )
    Profile.objects.create(user=user, role=data.role)
    return 201, user


@router.post("/login", response={200: TokenOut})
def login(request, data: LoginSchema):
    """Login dan mengembalikan pasangan access & refresh token JWT."""
    user = authenticate(username=data.username, password=data.password)
    if user is None:
        raise HttpError(401, "Username atau password salah.")
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


@router.post("/refresh", response={200: AccessTokenOut})
def refresh_token_view(request, data: RefreshTokenSchema):
    """Menukar refresh token yang masih valid dengan access token baru."""
    try:
        refresh = RefreshToken(data.refresh)
    except TokenError:
        raise HttpError(401, "Refresh token tidak valid atau sudah kadaluarsa.")
    return {"access": str(refresh.access_token)}


@router.get("/me", response=UserOut, auth=jwt_auth)
def get_me(request):
    """Mengambil data user yang sedang login."""
    return request.auth


@router.put("/me", response=UserOut, auth=jwt_auth)
def update_me(request, data: UpdateProfileSchema):
    """Memperbarui profil user yang sedang login."""
    user = request.auth
    if data.email is not None:
        if User.objects.exclude(id=user.id).filter(email=data.email).exists():
            raise HttpError(422, "Email sudah digunakan oleh user lain.")
        user.email = data.email
    if data.first_name is not None:
        user.first_name = data.first_name
    if data.last_name is not None:
        user.last_name = data.last_name
    user.save()
    return user
