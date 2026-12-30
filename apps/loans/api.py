from typing import Literal

from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router
from ninja.errors import HttpError

from apps.inventory.cache import invalidate_items_cache
from apps.inventory.models import Item
from apps.loans.models import Loan
from apps.loans.schemas import LoanIn, LoanOut
from apps.loans.tasks import enqueue_loan_notification
from apps.users.auth import AuthBearer, require_admin

User = get_user_model()

router = Router(tags=["Loans"])


@router.get("", response=list[LoanOut], auth=AuthBearer(), summary="Daftar transaksi peminjaman")
def list_loans(
    request,
    status: Literal["pending", "approved", "rejected", "returned"] | None = None,
):
    qs = Loan.objects.select_related("user", "item").all()
    if request.auth.role != User.Role.ADMIN:
        qs = qs.filter(user=request.auth)
    if status:
        qs = qs.filter(status=status)
    return qs


@router.get("/{loan_id}", response=LoanOut, auth=AuthBearer(), summary="Detail transaksi peminjaman")
def get_loan(request, loan_id: int):
    loan = get_object_or_404(Loan.objects.select_related("user", "item"), id=loan_id)
    if request.auth.role != User.Role.ADMIN and loan.user_id != request.auth.id:
        raise HttpError(403, "Anda tidak memiliki izin untuk melihat peminjaman ini.")
    return loan


@router.post("", response={201: LoanOut}, auth=AuthBearer(), summary="Ajukan peminjaman barang")
def create_loan(request, payload: LoanIn):
    item = get_object_or_404(Item, id=payload.item_id)
    if item.condition == Item.Condition.RUSAK_BERAT:
        raise HttpError(400, "Barang dalam kondisi rusak berat dan tidak dapat dipinjam.")
    if payload.quantity > item.stock:
        raise HttpError(
            400,
            f"Jumlah pinjam ({payload.quantity}) melebihi stok tersedia ({item.stock}).",
        )

    loan = Loan.objects.create(
        user=request.auth,
        item=item,
        quantity=payload.quantity,
        borrow_date=payload.borrow_date,
        return_date=payload.return_date,
        notes=payload.notes.strip() if payload.notes else None,
        status=Loan.Status.PENDING,
    )
    return 201, loan


@router.patch("/{loan_id}/approve", response=LoanOut, auth=AuthBearer(), summary="Setujui peminjaman (Admin)")
def approve_loan(request, loan_id: int):
    require_admin(request)
    with transaction.atomic():
        loan = get_object_or_404(
            Loan.objects.select_for_update().select_related("user"),
            id=loan_id,
        )
        if loan.status != Loan.Status.PENDING:
            raise HttpError(
                400,
                f"Peminjaman berstatus '{loan.status}' tidak dapat disetujui.",
            )

        item = Item.objects.select_for_update().get(pk=loan.item_id)
        if item.condition == Item.Condition.RUSAK_BERAT:
            raise HttpError(400, "Barang dalam kondisi rusak berat dan tidak dapat dipinjam.")
        if loan.quantity > item.stock:
            raise HttpError(
                400,
                f"Stok barang tidak mencukupi. Dibutuhkan {loan.quantity}, tersedia {item.stock}.",
            )

        item.stock -= loan.quantity
        item.save(update_fields=["stock", "updated_at"])

        loan.status = Loan.Status.APPROVED
        loan.save(update_fields=["status"])
        loan.item = item

        transaction.on_commit(invalidate_items_cache)
        transaction.on_commit(lambda: enqueue_loan_notification(loan))
        return loan


@router.patch("/{loan_id}/reject", response=LoanOut, auth=AuthBearer(), summary="Tolak peminjaman (Admin)")
def reject_loan(request, loan_id: int):
    require_admin(request)
    with transaction.atomic():
        loan = get_object_or_404(
            Loan.objects.select_for_update().select_related("user", "item"),
            id=loan_id,
        )
        if loan.status != Loan.Status.PENDING:
            raise HttpError(
                400,
                f"Peminjaman berstatus '{loan.status}' tidak dapat ditolak.",
            )

        loan.status = Loan.Status.REJECTED
        loan.save(update_fields=["status"])

        transaction.on_commit(lambda: enqueue_loan_notification(loan))
        return loan


@router.patch("/{loan_id}/return", response=LoanOut, auth=AuthBearer(), summary="Proses pengembalian barang (Admin)")
def return_loan(request, loan_id: int):
    require_admin(request)
    with transaction.atomic():
        loan = get_object_or_404(
            Loan.objects.select_for_update().select_related("user"),
            id=loan_id,
        )
        if loan.status != Loan.Status.APPROVED:
            raise HttpError(
                400,
                f"Hanya peminjaman berstatus 'approved' yang dapat dikembalikan (status saat ini: '{loan.status}').",
            )

        item = Item.objects.select_for_update().get(pk=loan.item_id)
        item.stock += loan.quantity
        item.save(update_fields=["stock", "updated_at"])

        loan.status = Loan.Status.RETURNED
        loan.actual_return_date = timezone.localdate()
        loan.save(update_fields=["status", "actual_return_date"])
        loan.item = item

        transaction.on_commit(invalidate_items_cache)
        return loan
