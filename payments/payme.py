import base64
import time
from datetime import datetime
from django.conf import settings

class PaymeError:
    INVALID_JSON_RPC_OBJECT = -32600
    METHOD_NOT_FOUND = -32601
    INVALID_PARAMS = -32602
    INTERNAL_ERROR = -32603
    INVALID_AMOUNT = -31001
    ORDER_NOT_FOUND = -31003
    TRANSACTION_NOT_FOUND = -31004
    CANNOT_PERFORM = -31008
    CANNOT_CANCEL = -31007


class PaymeAPI:
    def __init__(self):
        self.merchant_id = settings.PAYME_MERCHANT_ID
        self.secret_key = settings.PAYME_SECRET_KEY

    def verify_authorization(self, auth_header):
        """Verify Basic Auth header"""
        if not auth_header or not auth_header.startswith('Basic '):
            return False
        
        try:
            encoded = auth_header.split(' ')[1]
            decoded = base64.b64decode(encoded).decode('utf-8')
            login, password = decoded.split(':')
            
            if login == 'Paycom' and password == self.secret_key:
                return True
            return False
        except:
            return False

    def check_perform_transaction(self, params, order):
        """Check if transaction can be performed"""
        amount = params.get('amount')
        
        # Amount in tiyin (1 sum = 100 tiyin)
        order_amount = int(order.order_total * 100)
        
        if amount != order_amount:
            return {
                'error': {
                    'code': PaymeError.INVALID_AMOUNT,
                    'message': {
                        'ru': 'Неверная сумма',
                        'uz': 'Noto\'g\'ri summa',
                        'en': 'Invalid amount'
                    }
                }
            }
        
        if order.is_ordered:
            return {
                'error': {
                    'code': PaymeError.CANNOT_PERFORM,
                    'message': {
                        'ru': 'Заказ уже оплачен',
                        'uz': 'Buyurtma allaqachon to\'langan',
                        'en': 'Order already paid'
                    }
                }
            }
        
        return {
            'result': {
                'allow': True
            }
        }

    def create_transaction(self, params, order, transaction):
        """Create a new transaction"""
        current_time = int(time.time() * 1000)
        
        if transaction:
            # Check if transaction already exists
            if transaction.status == 0:
                # Check timeout (12 hours = 43200000 ms)
                if current_time - transaction.create_time > 43200000:
                    transaction.status = -1
                    transaction.reason = 4
                    transaction.save()
                    return {
                        'error': {
                            'code': PaymeError.CANNOT_PERFORM,
                            'message': {
                                'ru': 'Время транзакции истекло',
                                'uz': 'Tranzaksiya vaqti tugadi',
                                'en': 'Transaction timeout'
                            }
                        }
                    }
                return {
                    'result': {
                        'create_time': transaction.create_time,
                        'transaction': str(transaction.id),
                        'state': transaction.status
                    }
                }
            else:
                return {
                    'error': {
                        'code': PaymeError.CANNOT_PERFORM,
                        'message': {
                            'ru': 'Транзакция уже существует',
                            'uz': 'Tranzaksiya allaqachon mavjud',
                            'en': 'Transaction already exists'
                        }
                    }
                }
        
        return {
            'create_time': current_time,
            'new_transaction': True
        }

    def perform_transaction(self, transaction):
        """Perform/complete a transaction"""
        current_time = int(time.time() * 1000)
        
        if transaction.status == 1:
            return {
                'result': {
                    'transaction': str(transaction.id),
                    'perform_time': transaction.perform_time,
                    'state': 2
                }
            }
        
        if transaction.status != 0:
            return {
                'error': {
                    'code': PaymeError.CANNOT_PERFORM,
                    'message': {
                        'ru': 'Невозможно выполнить транзакцию',
                        'uz': 'Tranzaksiyani bajarib bo\'lmaydi',
                        'en': 'Cannot perform transaction'
                    }
                }
            }
        
        # Check timeout
        if current_time - transaction.create_time > 43200000:
            transaction.status = -1
            transaction.reason = 4
            transaction.save()
            return {
                'error': {
                    'code': PaymeError.CANNOT_PERFORM,
                    'message': {
                        'ru': 'Время транзакции истекло',
                        'uz': 'Tranzaksiya vaqti tugadi',
                        'en': 'Transaction timeout'
                    }
                }
            }
        
        return {
            'perform_time': current_time,
            'success': True
        }

    def cancel_transaction(self, transaction, reason):
        """Cancel a transaction"""
        current_time = int(time.time() * 1000)
        
        if transaction.status == 0:
            return {
                'cancel_time': current_time,
                'state': -1,
                'success': True
            }
        
        if transaction.status == 1:
            # Already performed - refund needed
            return {
                'cancel_time': current_time,
                'state': -2,
                'refund': True
            }
        
        return {
            'result': {
                'transaction': str(transaction.id),
                'cancel_time': transaction.cancel_time,
                'state': transaction.status
            }
        }

    def check_transaction(self, transaction):
        """Check transaction status"""
        state = transaction.status
        if state == 1:
            state = 2
        elif state == -1 and transaction.perform_time:
            state = -2
        
        return {
            'result': {
                'create_time': transaction.create_time,
                'perform_time': transaction.perform_time or 0,
                'cancel_time': transaction.cancel_time or 0,
                'transaction': str(transaction.id),
                'state': state,
                'reason': transaction.reason
            }
        }

    def generate_payment_url(self, order):
        """Generate payment URL for redirect"""
        amount = int(order.order_total * 100)  # Convert to tiyin
        
        params = f"m={self.merchant_id};ac.order_id={order.id};a={amount}"
        encoded = base64.b64encode(params.encode()).decode()
        
        if settings.PAYME_TEST_MODE:
            return f"[checkout.test.paycom.uz](https://checkout.test.paycom.uz/{encoded})"
        return f"[checkout.paycom.uz](https://checkout.paycom.uz/{encoded})"
