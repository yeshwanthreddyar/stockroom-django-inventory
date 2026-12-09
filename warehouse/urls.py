from django.urls import path
from . import views

app_name = "warehouse"
urlpatterns = [
    path("register/", views.register, name="register"),
    path("access-pending/", views.pending, name="pending"),
    path("", views.dashboard, name="dashboard"),
    path("inventory/", views.products, name="products"),
    path("inventory/new/", views.product_edit, name="product_new"),
    path("inventory/<int:pk>/edit/", views.product_edit, name="product_edit"),
    path("inventory/<int:pk>/stock/", views.stock, name="stock"),
    path("suppliers/", views.suppliers, name="suppliers"),
    path("suppliers/new/", views.supplier_edit, name="supplier_new"),
    path("suppliers/<int:pk>/edit/", views.supplier_edit, name="supplier_edit"),
    path("invoices/", views.invoices, name="invoices"),
    path("invoices/new/", views.invoice_new, name="invoice_new"),
    path("invoices/<int:pk>/", views.invoice, name="invoice"),
    path("invoices/<int:pk>/pdf/", views.invoice_download, name="invoice_download"),
    path("reports/", views.reports, name="reports"),
]
