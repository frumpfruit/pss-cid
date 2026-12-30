from django.contrib import admin

from apps.inventory.models import Category, Item


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "description")
    search_fields = ("name",)


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ("id", "item_code", "name", "category", "stock", "condition", "updated_at")
    list_filter = ("category", "condition")
    search_fields = ("item_code", "name")
