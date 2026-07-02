from django.shortcuts import render, get_object_or_404, redirect
from django.core.paginator import Paginator
from django.db.models import Q
from django.contrib import messages

from .models import Product, ReviewRating, ProductGallery
from category.models import Category
from carts.models import CartItem
from carts.views import _cart_id
from orders.models import OrderProduct


def store(request, category_slug=None):
    categories = None
    products = None

    if category_slug:
        categories = get_object_or_404(Category, slug=category_slug)
        products = Product.objects.filter(category=categories, is_available=True)
    else:
        products = Product.objects.filter(is_available=True).order_by('id')

    paginator = Paginator(products, 12)
    page = request.GET.get('page')
    paged_products = paginator.get_page(page)
    product_count = products.count()

    context = {
        'products': paged_products,
        'product_count': product_count,
    }
    return render(request, 'store/store.html', context)


def product_detail(request, category_slug, product_slug):
    try:
        single_product = Product.objects.get(category__slug=category_slug, slug=product_slug)
        in_cart = CartItem.objects.filter(cart__cart_id=_cart_id(request), product=single_product).exists()
    except Exception as e:
        raise e

    if request.user.is_authenticated:
        try:
            orderproduct = OrderProduct.objects.filter(user=request.user, product_id=single_product.id).exists()
        except OrderProduct.DoesNotExist:
            orderproduct = None
    else:
        orderproduct = None

    reviews = ReviewRating.objects.filter(product_id=single_product.id, status=True)
    product_gallery = ProductGallery.objects.filter(product_id=single_product.id)

    context = {
        'single_product': single_product,
        'in_cart': in_cart,
        'orderproduct': orderproduct,
        'reviews': reviews,
        'product_gallery': product_gallery,
    }
    return render(request, 'store/product_detail.html', context)


from django.db.models import Q

def search(request):
    products = Product.objects.filter(is_available=True).order_by('-created_date')
    product_count = 0
    keyword = ""

    if 'keyword' in request.GET:
        keyword = request.GET['keyword'].strip()
        if keyword:
            products = Product.objects.filter(
                Q(product_name__icontains=keyword) |
                Q(description__icontains=keyword) |
                Q(category__category_name__icontains=keyword)  # Kategoriya bo'yicha qidirish
            ).order_by('-created_date')
    
    product_count = products.count()

    context = {
        'products': products,
        'product_count': product_count,
        'keyword': keyword,   # qidiruv so'zini saqlash uchun
    }
    return render(request, 'store/store.html', context)

def submit_review(request, product_id):
    url = request.META.get('HTTP_REFERER')
    if request.method == 'POST':
        try:
            reviews = ReviewRating.objects.get(user=request.user, product_id=product_id)
            # Yangilash
            reviews.subject = request.POST.get('subject')
            reviews.rating = request.POST.get('rating')
            reviews.review = request.POST.get('review')
            reviews.ip = request.META.get('REMOTE_ADDR')
            reviews.save()
            messages.success(request, 'Sharhingiz yangilandi!')
            return redirect(url)
        except ReviewRating.DoesNotExist:
            # Yangi sharh
            reviews = ReviewRating()
            reviews.subject = request.POST.get('subject')
            reviews.rating = request.POST.get('rating')
            reviews.review = request.POST.get('review')
            reviews.ip = request.META.get('REMOTE_ADDR')
            reviews.product_id = product_id
            reviews.user = request.user
            reviews.save()
            messages.success(request, 'Sharhingiz qo\'shildi!')
            return redirect(url)
    return redirect(url)

from django.contrib.auth.decorators import login_required


from .forms import ProductForm

@login_required(login_url='login')
def add_product(request):

    if request.user.role != 'seller':
        messages.error(request, "Faqat sotuvchi mahsulot qo'sha oladi.")
        return redirect('dashboard')

    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)

        if form.is_valid():
            product = form.save(commit=False)
            product.user = request.user
            product.save()

            messages.success(request, "Mahsulot muvaffaqiyatli qo'shildi.")
            return redirect('dashboard')

    else:
        form = ProductForm()

    return render(request, 'store/add_product.html', {'form': form})