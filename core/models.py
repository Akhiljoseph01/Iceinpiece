from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = 'ADMIN', 'Admin'
        STAFF = 'STAFF', 'Staff'

    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STAFF)


class Product(models.Model):
    class Kind(models.TextChoices):
        PRODUCT = 'PRODUCT', 'Product'
        ADDON = 'ADDON', 'Add-on'

    name = models.CharField(max_length=120, unique=True)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.PRODUCT)
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    selling_price = models.DecimalField(max_digits=10, decimal_places=2)
    stock_quantity = models.IntegerField(default=0)
    image = models.ImageField(upload_to='products/', null=True, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self) -> str:
        return self.name


class Sale(models.Model):
    class PaymentMethod(models.TextChoices):
        CASH = 'CASH', 'Cash'
        UPI = 'UPI', 'UPI'

    staff = models.ForeignKey('core.User', on_delete=models.PROTECT, related_name='sales')
    payment_method = models.CharField(max_length=10, choices=PaymentMethod.choices)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self) -> str:
        return f"Sale #{self.pk}"


class SaleItem(models.Model):
    sale = models.ForeignKey('core.Sale', on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey('core.Product', on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    line_total = models.DecimalField(max_digits=12, decimal_places=2)


class StockLog(models.Model):
    class Reason(models.TextChoices):
        ADD_STOCK = 'ADD_STOCK', 'Add Stock'
        SALE = 'SALE', 'Sale'

    product = models.ForeignKey('core.Product', on_delete=models.PROTECT, related_name='stock_logs')
    user = models.ForeignKey('core.User', on_delete=models.PROTECT, related_name='stock_logs')
    change_qty = models.IntegerField()
    reason = models.CharField(max_length=20, choices=Reason.choices)
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self) -> str:
        return f"{self.product} ({self.change_qty})"
