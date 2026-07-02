from django.shortcuts import render
from store.models import Product

def home(request):
    # Eng yangi 8 ta mahsulot
    products = Product.objects.filter(is_available=True).order_by('-created_date')[:8]
    
    context = {
        'products': products,
    }
    return render(request, 'home.html', context)