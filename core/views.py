import json
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.db import transaction
from django.db.models import Count, Sum
from django.db.models.functions import Coalesce
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from .forms import CheckoutForm, StockAddForm, ProductCreateForm
from .models import Product, Sale, SaleItem, StockLog, User


def admin_required(view_func):
    @login_required
    def _wrapped(request: HttpRequest, *args, **kwargs):
        if getattr(request.user, 'role', None) != User.Role.ADMIN:
            return redirect('staff_pos')
        return view_func(request, *args, **kwargs)

    return _wrapped


def staff_required(view_func):
    @login_required
    def _wrapped(request: HttpRequest, *args, **kwargs):
        role = getattr(request.user, 'role', None)
        # Allow ADMIN to access staff-only views when acting as staff
        if role != User.Role.STAFF and not (
            role == User.Role.ADMIN and request.session.get('act_as_staff')
        ):
            return redirect('admin_dashboard')
        return view_func(request, *args, **kwargs)

    return _wrapped


def login_view(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect('post_login')

    form = AuthenticationForm(request, data=request.POST or None)
    form.fields['username'].widget.attrs.update({'class': 'form-control form-control-lg'})
    form.fields['password'].widget.attrs.update({'class': 'form-control form-control-lg'})

    if request.method == 'POST' and form.is_valid():
        user = authenticate(
            request,
            username=form.cleaned_data['username'],
            password=form.cleaned_data['password'],
        )
        if user is not None:
            login(request, user)
            return redirect('post_login')

    return render(request, 'login.html', {'form': form})


@login_required
def logout_view(request: HttpRequest) -> HttpResponse:
    logout(request)
    return redirect('login')


@login_required
def post_login_redirect(request: HttpRequest) -> HttpResponse:
    if getattr(request.user, 'role', None) == User.Role.ADMIN:
        return redirect('admin_dashboard')
    return redirect('staff_pos')


@admin_required
def admin_dashboard(request: HttpRequest) -> HttpResponse:
    now = timezone.localtime(timezone.now())
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    start_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    daily_revenue = (
        Sale.objects.filter(created_at__gte=start_of_day)
        .aggregate(v=Coalesce(Sum('total_amount'), Decimal('0.00')))
        .get('v')
    )
    monthly_revenue = (
        Sale.objects.filter(created_at__gte=start_of_month)
        .aggregate(v=Coalesce(Sum('total_amount'), Decimal('0.00')))
        .get('v')
    )

    total_expenses = Decimal('0.00')
    for log in StockLog.objects.filter(reason=StockLog.Reason.ADD_STOCK).select_related('product'):
        total_expenses += Decimal(log.change_qty) * log.product.cost_price

    profit_loss = monthly_revenue - total_expenses

    return render(
        request,
        'admin_dashboard.html',
        {
            'daily_revenue': daily_revenue,
            'monthly_revenue': monthly_revenue,
            'total_expenses': total_expenses,
            'profit_loss': profit_loss,
            'acting_as_staff': bool(request.session.get('act_as_staff')),
        },
    )


@login_required
def admin_act_as_staff(request: HttpRequest) -> HttpResponse:
    # Only admins can toggle this flag
    if getattr(request.user, 'role', None) == User.Role.ADMIN:
        request.session['act_as_staff'] = True
        messages.info(request, 'You are now acting as Staff. POS is enabled.')
        return redirect('staff_pos')
    return redirect('post_login')


@login_required
def admin_back_to_admin(request: HttpRequest) -> HttpResponse:
    if 'act_as_staff' in request.session:
        request.session.pop('act_as_staff', None)
        messages.info(request, 'Returned to Admin mode.')
    return redirect('admin_dashboard')


@admin_required
def admin_products(request: HttpRequest) -> HttpResponse:
    if request.method == 'POST':
        form = ProductCreateForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, 'Product added.')
            return redirect('admin_products')
        else:
            products = Product.objects.order_by('name')
            return render(request, 'admin_products.html', {'products': products, 'form': form})

    products = Product.objects.order_by('name')
    form = ProductCreateForm()
    return render(request, 'admin_products.html', {'products': products, 'form': form})


@admin_required
def admin_sales(request: HttpRequest) -> HttpResponse:
    sales = Sale.objects.select_related('staff').order_by('-created_at')[:200]
    return render(request, 'admin_sales.html', {'sales': sales})


@admin_required
def admin_staff_activity(request: HttpRequest) -> HttpResponse:
    qs = (
        User.objects.filter(role=User.Role.STAFF)
        .annotate(sales_count=Coalesce(Count('sales'), 0))
        .annotate(sales_total=Coalesce(Sum('sales__total_amount'), Decimal('0.00')))
        .values('username', 'sales_count', 'sales_total')
        .order_by('-sales_total')
    )
    return render(request, 'admin_staff_activity.html', {'rows': list(qs)})


@admin_required
def admin_stock_history(request: HttpRequest) -> HttpResponse:
    logs = StockLog.objects.select_related('product', 'user').order_by('-created_at')[:300]
    return render(request, 'admin_stock_history.html', {'logs': logs})


@staff_required
def staff_pos(request: HttpRequest) -> HttpResponse:
    products = Product.objects.filter(is_active=True).order_by('name')
    return render(
        request,
        'staff_pos.html',
        {'products': products, 'payment_methods': Sale.PaymentMethod.choices},
    )


@staff_required
@transaction.atomic
def staff_checkout(request: HttpRequest) -> HttpResponse:
    if request.method != 'POST':
        return redirect('staff_pos')

    form = CheckoutForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Please choose a payment method.')
        return redirect('staff_pos')

    try:
        items = json.loads(request.POST.get('items_json', '[]'))
    except json.JSONDecodeError:
        messages.error(request, 'Invalid cart data.')
        return redirect('staff_pos')

    if not items:
        messages.error(request, 'Cart is empty.')
        return redirect('staff_pos')

    product_ids = [int(i['product_id']) for i in items if 'product_id' in i]
    products = {p.id: p for p in Product.objects.select_for_update().filter(id__in=product_ids, is_active=True)}

    sale_total = Decimal('0.00')
    sale_items_payload = []

    for i in items:
        pid = int(i.get('product_id'))
        qty = int(i.get('quantity', 0))
        if qty <= 0:
            continue
        product = products.get(pid)
        if product is None:
            messages.error(request, 'One or more products are invalid.')
            return redirect('staff_pos')
        if product.stock_quantity < qty:
            messages.error(request, f'Not enough stock for {product.name}.')
            return redirect('staff_pos')

        unit_price = product.selling_price
        line_total = unit_price * Decimal(qty)
        sale_total += line_total
        sale_items_payload.append((product, qty, unit_price, line_total))

    if not sale_items_payload:
        messages.error(request, 'Cart is empty.')
        return redirect('staff_pos')

    sale = Sale.objects.create(
        staff=request.user,
        payment_method=form.cleaned_data['payment_method'],
        total_amount=sale_total,
    )

    for product, qty, unit_price, line_total in sale_items_payload:
        SaleItem.objects.create(
            sale=sale,
            product=product,
            quantity=qty,
            unit_price=unit_price,
            line_total=line_total,
        )
        product.stock_quantity -= qty
        product.save(update_fields=['stock_quantity'])
        StockLog.objects.create(
            product=product,
            user=request.user,
            change_qty=-qty,
            reason=StockLog.Reason.SALE,
        )

    messages.success(request, f'Bill saved. Total ₹ {sale.total_amount}')
    return redirect('staff_pos')


@login_required
@transaction.atomic
def stock_add(request: HttpRequest) -> HttpResponse:
    form = StockAddForm(request.POST or None)
    form.fields['product'].widget.attrs.update({'class': 'form-select form-select-lg'})
    form.fields['quantity'].widget.attrs.update({'class': 'form-control form-control-lg'})

    if request.method == 'POST' and form.is_valid():
        product = form.cleaned_data['product']
        qty = int(form.cleaned_data['quantity'])

        product = Product.objects.select_for_update().get(pk=product.pk)
        product.stock_quantity += qty
        product.save(update_fields=['stock_quantity'])

        StockLog.objects.create(
            product=product,
            user=request.user,
            change_qty=qty,
            reason=StockLog.Reason.ADD_STOCK,
        )

        messages.success(request, 'Stock updated.')
        return redirect('post_login')

    return render(request, 'stock_add.html', {'form': form})
