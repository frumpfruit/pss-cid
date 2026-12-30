from django.contrib import admin

from apps.loans.models import Loan


@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "item",
        "quantity",
        "borrow_date",
        "return_date",
        "actual_return_date",
        "status",
    )
    list_filter = ("status", "borrow_date", "return_date")
    search_fields = ("user__username", "item__name", "item__item_code")
