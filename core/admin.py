from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import Product, Sale, SaleItem, StockLog, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    fieldsets = DjangoUserAdmin.fieldsets + (("Role", {'fields': ('role',)}),)
    list_display = ('username', 'email', 'role', 'is_staff', 'is_superuser')
    list_filter = ('role', 'is_staff', 'is_superuser', 'is_active')


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'selling_price', 'stock_quantity', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name',)


class SaleItemInline(admin.TabularInline):
    model = SaleItem
    extra = 0


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ('id', 'created_at', 'staff', 'payment_method', 'total_amount')
    list_filter = ('payment_method', 'created_at')
    date_hierarchy = 'created_at'
    inlines = [SaleItemInline]


@admin.register(StockLog)
class StockLogAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'product', 'user', 'reason', 'change_qty')
    list_filter = ('reason', 'created_at')
    date_hierarchy = 'created_at'
