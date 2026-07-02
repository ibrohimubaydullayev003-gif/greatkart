import json
import time
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.mail import EmailMessage
from django.template.loader import render_to_string

from orders.models import Order, Payment, OrderProduct
from carts.models import CartItem
from .models import PaymeTransaction, ClickTransaction
from .payme import PaymeAPI, PaymeError
from .click import ClickAPI, ClickError


@login_required(login_url='login')
def payment_select(request, order_number):
    """Select payment method page"""
    order = get_object_or_404(Order, order_number=order_number, user=request.user, is_ordered=False)
    
    payme_api = PaymeAPI()
    click_api = ClickAPI()
    
    payme_url = payme_api.generate_payment_url(order)
    click_url = click_api.generate_payment_url(order)
    
    context = {
        'order': order,
        'payme_url': payme_url,
        'click_url': click_url,
    }
    return render(request, 'payments/payment_select.html', context)


@csrf_exempt
def payme_callback(request):
    """Payme Merchant API endpoint"""
    payme = PaymeAPI()
    
    # Verify authorization
    auth_header = request.headers.get('Authorization', '')
    if not payme.verify_authorization(auth_header):
        return JsonResponse({
            'error': {
                'code': -32504,
                'message': 'Unauthorized'
            }
        })
    
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({
            'error': {
                'code': PaymeError.INVALID_JSON_RPC_OBJECT,
                'message': 'Invalid JSON'
            }
        })
    
    method = data.get('method')
    params = data.get('params', {})
    request_id = data.get('id')
    
    if method == 'CheckPerformTransaction':
        order_id = params.get('account', {}).get('order_id')
        try:
            order = Order.objects.get(id=order_id, is_ordered=False)
            result = payme.check_perform_transaction(params, order)
        except Order.DoesNotExist:
            result = {
                'error': {
                    'code': PaymeError.ORDER_NOT_FOUND,
                    'message': {
                        'ru': 'Заказ не найден',
                        'uz': 'Buyurtma topilmadi',
                        'en': 'Order not found'
                    }
                }
            }
    
    elif method == 'CreateTransaction':
        order_id = params.get('account', {}).get('order_id')
        payme_id = params.get('id')
        amount = params.get('amount')
        create_time = params.get('time')
        
        try:
            order = Order.objects.get(id=order_id, is_ordered=False)
            transaction = PaymeTransaction.objects.filter(
                order=order,
                payme_transaction_id=payme_id
            ).first()
            
            api_result = payme.create_transaction(params, order, transaction)
            
            if api_result.get('new_transaction'):
                transaction = PaymeTransaction.objects.create(
                    order=order,
                    payme_transaction_id=payme_id,
                    amount=amount,
                    create_time=api_result['create_time'],
                    status=0
                )
                result = {
                    'result': {
                        'create_time': transaction.create_time,
                        'transaction': str(transaction.id),
                        'state': 1
                    }
                }
            else:
                result = api_result
        except Order.DoesNotExist:
            result = {
                'error': {
                    'code': PaymeError.ORDER_NOT_FOUND,
                    'message': 'Order not found'
                }
            }
    
    elif method == 'PerformTransaction':
        trans_id = params.get('id')
        
        transaction = PaymeTransaction.objects.filter(payme_transaction_id=trans_id).first()
        if not transaction:
            result = {
                'error': {
                    'code': PaymeError.TRANSACTION_NOT_FOUND,
                    'message': 'Transaction not found'
                }
            }
        else:
            api_result = payme.perform_transaction(transaction)
            
            if api_result.get('success'):
                transaction.status = 1
                transaction.perform_time = api_result['perform_time']
                transaction.save()
                
                # Complete the order
                complete_order(transaction.order, 'Payme', trans_id)
                
                result = {
                    'result': {
                        'transaction': str(transaction.id),
                        'perform_time': transaction.perform_time,
                        'state': 2
                    }
                }
            else:
                result = api_result
    
    elif method == 'CancelTransaction':
        trans_id = params.get('id')
        reason = params.get('reason')
        
        transaction = PaymeTransaction.objects.filter(payme_transaction_id=trans_id).first()
        if not transaction:
            result = {
                'error': {
                    'code': PaymeError.TRANSACTION_NOT_FOUND,
                    'message': 'Transaction not found'
                }
            }
        else:
            api_result = payme.cancel_transaction(transaction, reason)
            
            if api_result.get('success'):
                transaction.status = api_result['state']
                transaction.cancel_time = api_result['cancel_time']
                transaction.reason = reason
                transaction.save()
            
            result = {
                'result': {
                    'transaction': str(transaction.id),
                    'cancel_time': transaction.cancel_time or api_result.get('cancel_time'),
                    'state': transaction.status
                }
            }
    
    elif method == 'CheckTransaction':
        trans_id = params.get('id')
        
        transaction = PaymeTransaction.objects.filter(payme_transaction_id=trans_id).first()
        if not transaction:
            result = {
                'error': {
                    'code': PaymeError.TRANSACTION_NOT_FOUND,
                    'message': 'Transaction not found'
                }
            }
        else:
            result = payme.check_transaction(transaction)
    
    elif method == 'GetStatement':
        from_time = params.get('from')
        to_time = params.get('to')
        
        transactions = PaymeTransaction.objects.filter(
            create_time__gte=from_time,
            create_time__lte=to_time
        )
        
        result = {
            'result': {
                'transactions': [
                    {
                        'id': t.payme_transaction_id,
                        'time': t.create_time,
                        'amount': t.amount,
                        'account': {'order_id': t.order_id},
                        'create_time': t.create_time,
                        'perform_time': t.perform_time or 0,
                        'cancel_time': t.cancel_time or 0,
                        'transaction': str(t.id),
                        'state': t.status,
                        'reason': t.reason
                    }
                    for t in transactions
                ]
            }
        }
    
    else:
        result = {
            'error': {
                'code': PaymeError.METHOD_NOT_FOUND,
                'message': 'Method not found'
            }
        }
    
    response = {'id': request_id}
    response.update(result)
    return JsonResponse(response)


@csrf_exempt
def click_prepare(request):
    """Click Prepare endpoint"""
    click = ClickAPI()
    
    data = {
        'click_trans_id': request.POST.get('click_trans_id'),
        'service_id': request.POST.get('service_id'),
        'merchant_trans_id': request.POST.get('merchant_trans_id'),
        'amount': request.POST.get('amount'),
        'action': request.POST.get('action'),
        'sign_time': request.POST.get('sign_time'),
        'sign_string': request.POST.get('sign_string'),
    }
    
    # Verify signature
    if not click.check_sign(data, data['sign_string']):
        return JsonResponse({
            'error': ClickError.SIGN_CHECK_FAILED,
            'error_note': 'Sign check failed'
        })
    
    order_id = data['merchant_trans_id']
    try:
        order = Order.objects.get(id=order_id)
    except Order.DoesNotExist:
        return JsonResponse({
            'error': ClickError.USER_NOT_FOUND,
            'error_note': 'Order not found'
        })
    
    result = click.prepare(data, order)
    
    if result.get('error') == ClickError.SUCCESS:
        # Create transaction
        ClickTransaction.objects.create(
            order=order,
            click_trans_id=data['click_trans_id'],
            service_id=data['service_id'],
            merchant_trans_id=data['merchant_trans_id'],
            amount=int(float(data['amount'])),
            sign_time=data['sign_time'],
            sign_string=data['sign_string'],
            status=0
        )
    
    return JsonResponse(result)


@csrf_exempt
def click_complete(request):
    """Click Complete endpoint"""
    click = ClickAPI()
    
    data = {
        'click_trans_id': request.POST.get('click_trans_id'),
        'service_id': request.POST.get('service_id'),
        'merchant_trans_id': request.POST.get('merchant_trans_id'),
        'merchant_prepare_id': request.POST.get('merchant_prepare_id'),
        'amount': request.POST.get('amount'),
        'action': request.POST.get('action'),
        'sign_time': request.POST.get('sign_time'),
        'sign_string': request.POST.get('sign_string'),
        'error': request.POST.get('error'),
    }
    
    # Verify signature
    if not click.check_sign(data, data['sign_string']):
        return JsonResponse({
            'error': ClickError.SIGN_CHECK_FAILED,
            'error_note': 'Sign check failed'
        })
    
    order_id = data['merchant_trans_id']
    try:
        order = Order.objects.get(id=order_id)
        transaction = ClickTransaction.objects.filter(
            order=order,
            click_trans_id=data['click_trans_id']
        ).first()
    except Order.DoesNotExist:
        return JsonResponse({
            'error': ClickError.USER_NOT_FOUND,
            'error_note': 'Order not found'
        })
    
    result = click.complete(data, order, transaction)
    
    if result.get('success'):
        transaction.status = 1
        transaction.save()
        
        # Complete the order
        complete_order(order, 'Click', data['click_trans_id'])
    
    return JsonResponse(result)


def click_return(request):
    """Click return URL handler"""
    order_id = request.GET.get('order_id')
    
    try:
        order = Order.objects.get(id=order_id)
        if order.is_ordered:
            messages.success(request, 'To\'lov muvaffaqiyatli amalga oshirildi!')
            return redirect('order_complete') + f'?order_number={order.order_number}'
        else:
            messages.info(request, 'To\'lov jarayonda. Iltimos, kutib turing.')
            return redirect('dashboard')
    except Order.DoesNotExist:
        messages.error(request, 'Buyurtma topilmadi')
        return redirect('home')


def complete_order(order, payment_method, transaction_id):
    """Complete order after successful payment"""
    # Create Payment record
    payment = Payment.objects.create(
        user=order.user,
        payment_id=transaction_id,
        payment_method=payment_method,
        amount_paid=str(order.order_total),
        status='Completed'
    )
    
    order.payment = payment
    order.is_ordered = True
    order.status = 'Accepted'
    order.save()
    
    # Move cart items to ordered products
    cart_items = CartItem.objects.filter(user=order.user)
    
    for item in cart_items:
        order_product = OrderProduct.objects.create(
            order=order,
            payment=payment,
            user=order.user,
            product=item.product,
            quantity=item.quantity,
            product_price=item.product.price,
            ordered=True
        )
        order_product.variations.set(item.variations.all())
        order_product.save()
        
        # Reduce stock
        product = item.product
        product.stock -= item.quantity
        product.save()
    
    # Clear cart
    cart_items.delete()
    
    # Send email notification
    try:
        mail_subject = 'Buyurtmangiz uchun rahmat!'
        message = render_to_string('orders/order_received_email.html', {
            'user': order.user,
            'order': order,
        })
        to_email = order.email
        send_email = EmailMessage(mail_subject, message, to=[to_email])
        send_email.send()
    except:
        pass
