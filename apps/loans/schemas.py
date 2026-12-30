from datetime import date, datetime

from ninja import Schema
from pydantic import Field, model_validator


class LoanUserOut(Schema):
    id: int
    username: str
    email: str
    nim_nip: str | None = None


class LoanItemOut(Schema):
    id: int
    name: str
    item_code: str
    condition: str
    stock: int


class LoanIn(Schema):
    item_id: int = Field(..., ge=1)
    quantity: int = Field(..., ge=1)
    borrow_date: date
    return_date: date
    notes: str | None = None

    @model_validator(mode="after")
    def validate_dates(self):
        if self.return_date < self.borrow_date:
            raise ValueError("Tanggal pengembalian tidak boleh lebih awal dari tanggal peminjaman.")
        return self


class LoanOut(Schema):
    id: int
    user: LoanUserOut
    item: LoanItemOut
    quantity: int
    borrow_date: date
    return_date: date
    actual_return_date: date | None = None
    status: str
    notes: str | None = None
    created_at: datetime
