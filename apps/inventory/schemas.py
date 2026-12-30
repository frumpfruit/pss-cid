from datetime import datetime
from typing import Literal

from ninja import Schema
from pydantic import Field, field_validator


class MessageOut(Schema):
    detail: str


class CategoryIn(Schema):
    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Nama kategori tidak boleh kosong.")
        return cleaned


class CategoryOut(Schema):
    id: int
    name: str
    description: str | None = None


class ItemIn(Schema):
    category_id: int = Field(..., ge=1)
    name: str = Field(..., min_length=1, max_length=150)
    item_code: str = Field(..., min_length=1, max_length=50)
    stock: int = Field(..., ge=0)
    condition: Literal["baik", "rusak_ringan", "rusak_berat"] = "baik"

    @field_validator("name", "item_code")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field tidak boleh kosong.")
        return cleaned


class ItemOut(Schema):
    id: int
    category_id: int
    category_name: str
    name: str
    item_code: str
    stock: int
    condition: str
    created_at: datetime
    updated_at: datetime

    @staticmethod
    def resolve_category_name(obj) -> str:
        if isinstance(obj, dict):
            return obj["category_name"]
        return obj.category.name
