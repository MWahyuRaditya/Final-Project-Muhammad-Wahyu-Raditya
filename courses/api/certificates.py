from ninja import Router
from ninja.errors import HttpError

from courses.models import Certificate
from courses.schemas import CertificateOut

certificate_router = Router(tags=["Certificates"])


@certificate_router.get("/verify/{code}", response=CertificateOut, auth=None)
def verify_certificate(request, code: str):
    """Verifikasi keaslian sertifikat lewat kode unik. Endpoint publik, tanpa login."""
    certificate = Certificate.objects.select_related("enrollment__course", "enrollment__student__user").filter(code=code).first()
    if certificate is None:
        raise HttpError(404, "Kode sertifikat tidak ditemukan.")
    return certificate