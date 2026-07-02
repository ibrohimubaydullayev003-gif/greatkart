from django.contrib import admin
from .models import PaymeTransaction, ClickTransaction

@admin.register(PaymeTransaction)
class PaymeTransactionAdmin(admin.ModelAdmin):
    list_display = ['order', 'payme_transaction_id', 'amount', 'status', 'created_at']
    list_filter = ['status']
    search_fields = ['order__order_number', 'payme_transaction_id']


@admin.register(ClickTransaction)
class ClickTransactionAdmin(admin.ModelAdmin):
    list_display = ['order', 'click_trans_id', 'amount', 'status', 'created_at']
    list_filter = ['status']
    search_fields = ['order__order_number', 'click_trans_id']
