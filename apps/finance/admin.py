from django.contrib import admin

from .models import FinancialTransaction


@admin.register(FinancialTransaction)
class FinancialTransactionAdmin(admin.ModelAdmin):
    list_display = ('title', 'organization', 'transaction_type', 'category', 'amount', 'transaction_date', 'project')
    list_filter = ('transaction_type', 'category', 'organization')
    search_fields = ('title', 'notes', 'organization__name')
