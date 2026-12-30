from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Custom user model with role-based access and NIM/NIP identifier."""

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin / Laboran"
        USER = "user", "Peminjam / Mahasiswa"

    email = models.EmailField(unique=True)
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.USER,
    )
    nim_nip = models.CharField(max_length=50, blank=True, null=True)

    class Meta:
        db_table = "users"
        ordering = ["id"]

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.username} ({self.role})"
