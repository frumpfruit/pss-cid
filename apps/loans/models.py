from django.conf import settings
from django.db import models

from apps.inventory.models import Item


class Loan(models.Model):
    """Laboratory item loan transaction."""

    class Status(models.TextChoices):
        PENDING = "pending", "Menunggu Persetujuan"
        APPROVED = "approved", "Disetujui"
        REJECTED = "rejected", "Ditolak"
        RETURNED = "returned", "Dikembalikan"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="loans",
    )
    item = models.ForeignKey(
        Item,
        on_delete=models.PROTECT,
        related_name="loans",
    )
    quantity = models.PositiveIntegerField()
    borrow_date = models.DateField()
    return_date = models.DateField()
    actual_return_date = models.DateField(blank=True, null=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "loans"
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"Loan #{self.id} - {self.user.username} -> {self.item.item_code} ({self.status})"
