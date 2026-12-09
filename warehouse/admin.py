from django.contrib import admin
from .models import Invoice, InvoiceLine, Movement, Product, Supplier


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Product)
class ProductAdmin(ReadOnlyAdmin):
    list_display = ["sku", "name", "supplier", "unit_price", "stock", "active"]
    list_filter = ["active", "supplier"]
    search_fields = ["sku", "name"]


@admin.register(Invoice)
class InvoiceAdmin(ReadOnlyAdmin):
    list_display = ["number", "customer", "created_at", "total", "created_by"]


admin.site.register(Movement, ReadOnlyAdmin)
admin.site.register(InvoiceLine, ReadOnlyAdmin)
admin.site.register(Supplier, ReadOnlyAdmin)
