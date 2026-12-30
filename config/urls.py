"""Root URL configuration and Django Ninja API setup."""

from django.contrib import admin
from django.db import connection
from django.http import Http404
from django.urls import path
from django.views.generic import RedirectView
from ninja import NinjaAPI
from ninja.errors import AuthenticationError, HttpError, ValidationError

from apps.inventory.api import categories_router, items_router
from apps.loans.api import router as loans_router
from apps.users.api import router as auth_router

api = NinjaAPI(
    title="Sistem Peminjaman Barang & Inventaris Laboratorium API",
    version="1.0.0",
    description=(
        "REST API berbasis Django Ninja untuk pengelolaan inventaris dan peminjaman "
        "barang laboratorium (PSS — UDINUS PSDKU Kediri)."
    ),
)


@api.exception_handler(HttpError)
def handle_http_error(request, exc: HttpError):
    return api.create_response(
        request,
        {"detail": exc.message},
        status=exc.status_code,
    )


@api.exception_handler(AuthenticationError)
def handle_auth_error(request, exc: AuthenticationError):
    return api.create_response(
        request,
        {"detail": "Autentikasi diperlukan. Sertakan Bearer token yang valid."},
        status=401,
    )


@api.exception_handler(ValidationError)
def handle_validation_error(request, exc: ValidationError):
    messages = []
    for err in exc.errors:
        loc = ".".join(str(part) for part in err.get("loc", []) if part != "body")
        msg = err.get("msg", "Input tidak valid.")
        messages.append(f"{loc}: {msg}" if loc else msg)
    detail_text = "; ".join(messages) if messages else "Validasi input gagal."
    return api.create_response(
        request,
        {"detail": detail_text, "errors": exc.errors},
        status=422,
    )


@api.exception_handler(Http404)
def handle_not_found(request, exc: Http404):
    return api.create_response(
        request,
        {"detail": "Data tidak ditemukan."},
        status=404,
    )


@api.get("/health", auth=None, tags=["Health"], summary="Cek status API dan koneksi database")
def health_check(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return {"status": "ok", "database": "connected"}


api.add_router("/auth", auth_router)
api.add_router("/categories", categories_router)
api.add_router("/items", items_router)
api.add_router("/loans", loans_router)

urlpatterns = [
    path("", RedirectView.as_view(url="/api/docs", permanent=False)),
    path("admin/", admin.site.urls),
    path("api/", api.urls),
]
