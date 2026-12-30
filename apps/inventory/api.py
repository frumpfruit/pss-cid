from typing import Literal

from django.core.cache import cache
from django.db.models import ProtectedError, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from ninja import Router
from ninja.errors import HttpError

from apps.inventory.cache import (
    ITEMS_CACHE_TTL_SECONDS,
    build_items_cache_key,
    invalidate_items_cache,
)
from apps.inventory.models import Category, Item
from apps.inventory.schemas import CategoryIn, CategoryOut, ItemIn, ItemOut, MessageOut
from apps.users.auth import AuthBearer, require_admin

categories_router = Router(tags=["Categories"])
items_router = Router(tags=["Items"])


@categories_router.get("", response=list[CategoryOut], auth=AuthBearer(), summary="Daftar semua kategori")
def list_categories(request):
    return Category.objects.all()


@categories_router.post("", response={201: CategoryOut}, auth=AuthBearer(), summary="Tambah kategori baru (Admin)")
def create_category(request, payload: CategoryIn):
    require_admin(request)
    if Category.objects.filter(name__iexact=payload.name).exists():
        raise HttpError(400, f"Kategori '{payload.name}' sudah ada.")

    category = Category.objects.create(
        name=payload.name,
        description=payload.description.strip() if payload.description else None,
    )
    return 201, category


@categories_router.put("/{category_id}", response=CategoryOut, auth=AuthBearer(), summary="Ubah data kategori (Admin)")
def update_category(request, category_id: int, payload: CategoryIn):
    require_admin(request)
    category = get_object_or_404(Category, id=category_id)
    if Category.objects.filter(name__iexact=payload.name).exclude(id=category.id).exists():
        raise HttpError(400, f"Kategori '{payload.name}' sudah digunakan.")

    category.name = payload.name
    category.description = payload.description.strip() if payload.description else None
    category.save()
    invalidate_items_cache()
    return category


@categories_router.delete("/{category_id}", response=MessageOut, auth=AuthBearer(), summary="Hapus kategori (Admin)")
def delete_category(request, category_id: int):
    require_admin(request)
    category = get_object_or_404(Category, id=category_id)
    try:
        category.delete()
    except ProtectedError as exc:
        raise HttpError(
            400,
            "Kategori tidak dapat dihapus karena masih memiliki barang inventaris.",
        ) from exc
    invalidate_items_cache()
    return {"detail": "Kategori berhasil dihapus."}


@items_router.get("", response=list[ItemOut], auth=AuthBearer(), summary="Daftar inventaris barang dengan filter")
def list_items(
    request,
    response: HttpResponse,
    search: str | None = None,
    category_id: int | None = None,
    condition: Literal["baik", "rusak_ringan", "rusak_berat"] | None = None,
):
    cache_key = build_items_cache_key(search, category_id, condition)
    cached_items = cache.get(cache_key)
    if cached_items is not None:
        response["X-Cache"] = "HIT"
        return cached_items

    qs = Item.objects.select_related("category").all()
    if search:
        term = search.strip()
        if term:
            qs = qs.filter(Q(name__icontains=term) | Q(item_code__icontains=term))
    if category_id is not None:
        qs = qs.filter(category_id=category_id)
    if condition:
        qs = qs.filter(condition=condition)

    data = [ItemOut.from_orm(item).model_dump(mode="json") for item in qs]
    cache.set(cache_key, data, timeout=ITEMS_CACHE_TTL_SECONDS)
    response["X-Cache"] = "MISS"
    return data


@items_router.get("/{item_id}", response=ItemOut, auth=AuthBearer(), summary="Detail satu barang inventaris")
def get_item(request, item_id: int):
    return get_object_or_404(Item.objects.select_related("category"), id=item_id)


@items_router.post("", response={201: ItemOut}, auth=AuthBearer(), summary="Tambah barang inventaris (Admin)")
def create_item(request, payload: ItemIn):
    require_admin(request)
    category = Category.objects.filter(id=payload.category_id).first()
    if not category:
        raise HttpError(400, f"Kategori dengan id {payload.category_id} tidak ditemukan.")
    if Item.objects.filter(item_code__iexact=payload.item_code).exists():
        raise HttpError(400, f"Kode barang '{payload.item_code}' sudah terdaftar.")

    item = Item.objects.create(
        category=category,
        name=payload.name,
        item_code=payload.item_code,
        stock=payload.stock,
        condition=payload.condition,
    )
    invalidate_items_cache()
    return 201, item


@items_router.put("/{item_id}", response=ItemOut, auth=AuthBearer(), summary="Ubah data/stok barang (Admin)")
def update_item(request, item_id: int, payload: ItemIn):
    require_admin(request)
    item = get_object_or_404(Item.objects.select_related("category"), id=item_id)
    category = Category.objects.filter(id=payload.category_id).first()
    if not category:
        raise HttpError(400, f"Kategori dengan id {payload.category_id} tidak ditemukan.")
    if Item.objects.filter(item_code__iexact=payload.item_code).exclude(id=item.id).exists():
        raise HttpError(400, f"Kode barang '{payload.item_code}' sudah digunakan.")

    item.category = category
    item.name = payload.name
    item.item_code = payload.item_code
    item.stock = payload.stock
    item.condition = payload.condition
    item.save()
    invalidate_items_cache()
    return item


@items_router.delete("/{item_id}", response=MessageOut, auth=AuthBearer(), summary="Hapus barang inventaris (Admin)")
def delete_item(request, item_id: int):
    require_admin(request)
    item = get_object_or_404(Item, id=item_id)
    try:
        item.delete()
    except ProtectedError as exc:
        raise HttpError(
            400,
            "Barang tidak dapat dihapus karena masih memiliki riwayat transaksi peminjaman.",
        ) from exc
    invalidate_items_cache()
    return {"detail": "Barang inventaris berhasil dihapus."}
