import hashlib
import time
from django.conf import settings

class ClickError:
    SUCCESS = 0
    SIGN_CHECK_FAILED = -1
    INVALID_AMOUNT = -2
    ACTION_NOT_FOUND = -3
    ALREADY_PAID = -4
    USER_NOT_FOUND = -5
    TRANSACTION_NOT_FOUND = -6
    BAD_REQUEST = -8
    TRANSACTION_CANCELLED = -9


class ClickAPI:
    def __init__(self):
        self.merchant_id = settings.CLICK_MERCHANT_ID
        self.service_id = settings.CLICK_SERVICE_ID
        self.secret_key = settings.CLICK_SECRET_KEY

    def check_sign(self, data, sign_string):
        """Verify Click signature"""
        click_trans_id = data.get('click_trans_id', '')
        service_id = data.get('service_id', '')
        merchant_trans_id = data.get('merchant_trans_id', '')
        amount = data.get('amount', '')
        action = data.get('action', '')
        sign_time = data.get('sign_time', '')

        sign_source = f"{click_trans_id}{service_id}{self.secret_key}{merchant_trans_id}{amount}{action}{sign_time}"
        
        hash_sign = hashlib.md5(sign_source.encode()).hexdigest()
        
        return hash_sign == sign_string

    def prepare(self, data, order):
        """Prepare transaction (Action 0)"""
        if order.is_ordered:
            return {
                'error': ClickError.ALREADY_PAID,
                'error_note': 'Already paid'
            }
        
        click_amount = float(data.get('amount', 0))
        order_amount = float(order.order_total)
        
        if abs(click_amount - order_amount) > 0.01:
            return {
                'error': ClickError.INVALID_AMOUNT,
                'error_note': 'Invalid amount'
            }
        
        return {
            'click_trans_id': data.get('click_trans_id'),
            'merchant_trans_id': str(order.id),
            'merchant_prepare_id': str(order.id),
            'error': ClickError.SUCCESS,
            'error_note': 'Success'
        }

    def complete(self, data, order, transaction):
        """Complete transaction (Action 1)"""
        if not transaction:
            return {
                'error': ClickError.TRANSACTION_NOT_FOUND,
                'error_note': 'Transaction not found'
            }
        
        if transaction.status == -1:
            return {
                'error': ClickError.TRANSACTION_CANCELLED,
                'error_note': 'Transaction cancelled'
            }
        
        if order.is_ordered:
            return {
                'error': ClickError.ALREADY_PAID,
                'error_note': 'Already paid'
            }
        
        error_code = int(data.get('error', 0))
        if error_code < 0:
            transaction.status = -1
            transaction.save()
            return {
                'error': error_code,
                'error_note': 'Transaction error'
            }
        
        return {
            'click_trans_id': data.get('click_trans_id'),
            'merchant_trans_id': str(order.id),
            'merchant_confirm_id': str(order.id),
            'error': ClickError.SUCCESS,
            'error_note': 'Success',
            'success': True
        }

    def generate_payment_url(self, order):
        """Generate Click payment URL"""
        amount = float(order.order_total)
        
        params = {
            'service_id': self.service_id,
            'merchant_id': self.merchant_id,
            'amount': amount,
            'transaction_param': order.id,
            'return_url': f'[localhost](http://localhost:8000/payments/click/return/?order_id={order.id})'
        }
        
        query = '&'.join([f'{k}={v}' for k, v in params.items()])
        return f"[my.click.uz](https://my.click.uz/services/pay?{query})"
