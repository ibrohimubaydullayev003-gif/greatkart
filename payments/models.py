from django.db import models
from orders.models import Order

class PaymeTransaction(models.Model):
    STATUS_CHOICES = (
        (0, 'Kutilmoqda'),
        (1, 'To\'landi'),
        (-1, 'Bekor qilindi'),
        (2, 'Qaytarildi'),
    )
    
    order = models.ForeignKey(Order, on_delete=models.CASCADE)
    transaction_id = models.CharField(max_length=255, blank=True, null=True)
    payme_transaction_id = models.CharField(max_length=255, blank=True, null=True)
    amount = models.BigIntegerField()
    status = models.IntegerField(choices=STATUS_CHOICES, default=0)
    create_time = models.BigIntegerField(blank=True, null=True)
    perform_time = models.BigIntegerField(blank=True, null=True)
    cancel_time = models.BigIntegerField(blank=True, null=True)
    reason = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Payme: {self.order.order_number}"


class ClickTransaction(models.Model):
    STATUS_CHOICES = (
        (0, 'Kutilmoqda'),
        (1, 'To\'landi'),
        (-1, 'Bekor qilindi'),
    )
    
    order = models.ForeignKey(Order, on_delete=models.CASCADE)
    click_trans_id = models.CharField(max_length=255, blank=True, null=True)
    service_id = models.CharField(max_length=255, blank=True, null=True)
    merchant_trans_id = models.CharField(max_length=255, blank=True, null=True)
    amount = models.BigIntegerField()
    status = models.IntegerField(choices=STATUS_CHOICES, default=0)
    sign_time = models.CharField(max_length=255, blank=True, null=True)
    sign_string = models.CharField(max_length=255, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Click: {self.order.order_number}"
