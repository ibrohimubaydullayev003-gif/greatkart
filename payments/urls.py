from django.urls import path
from . import views

urlpatterns = [
    path('select/<str:order_number>/', views.payment_select, name='payment_select'),
    path('payme/callback/', views.payme_callback, name='payme_callback'),
    path('click/prepare/', views.click_prepare, name='click_prepare'),
    path('click/complete/', views.click_complete, name='click_complete'),
    path('click/return/', views.click_return, name='click_return'),
]
