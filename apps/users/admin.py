from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from apps.users.models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("id", "username", "email", "role", "nim_nip", "is_active")
    list_filter = ("role", "is_active", "is_staff")
    search_fields = ("username", "email", "nim_nip", "first_name", "last_name")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Informasi Lab", {"fields": ("role", "nim_nip")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("Informasi Lab", {"fields": ("email", "role", "nim_nip")}),
    )
