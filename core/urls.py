from django.urls import path

from . import views

urlpatterns = [
    path('', views.post_login_redirect, name='home'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('post-login/', views.post_login_redirect, name='post_login'),
    path('act-as-staff/', views.admin_act_as_staff, name='admin_act_as_staff'),
    path('back-to-admin/', views.admin_back_to_admin, name='admin_back_to_admin'),
    path('dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('products/', views.admin_products, name='admin_products'),
    path('sales/', views.admin_sales, name='admin_sales'),
    path('staff-activity/', views.admin_staff_activity, name='admin_staff_activity'),
    path('stock-history/', views.admin_stock_history, name='admin_stock_history'),
    path('pos/', views.staff_pos, name='staff_pos'),
    path('pos/checkout/', views.staff_checkout, name='staff_checkout'),
    path('stock/add/', views.stock_add, name='stock_add'),
]
