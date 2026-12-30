from django.db import models


class Category(models.Model):
    """Category of laboratory inventory items."""

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)

    class Meta:
        db_table = "categories"
        ordering = ["name"]
        verbose_name_plural = "Categories"

    def __str__(self) -> str:
        return self.name


class Item(models.Model):
    """Laboratory inventory item."""

    class Condition(models.TextChoices):
        BAIK = "baik", "Baik"
        RUSAK_RINGAN = "rusak_ringan", "Rusak Ringan"
        RUSAK_BERAT = "rusak_berat", "Rusak Berat"

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="items",
    )
    name = models.CharField(max_length=150)
    item_code = models.CharField(max_length=50, unique=True)
    stock = models.PositiveIntegerField(default=0)
    condition = models.CharField(
        max_length=20,
        choices=Condition.choices,
        default=Condition.BAIK,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "items"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"[{self.item_code}] {self.name}"
