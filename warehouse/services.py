from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from .models import Invoice, InvoiceLine, Movement, Product

MAX_QUANTITY = 10_000
MAX_STOCK = 1_000_000


@transaction.atomic
def adjust_stock(*, product_id, delta, reason, user):
    if not isinstance(delta, int) or not delta or abs(delta) > MAX_QUANTITY:
        raise ValidationError("Enter a non-zero stock change between -10,000 and 10,000.")
    reason = reason.strip()
    if not reason or len(reason) > 120:
        raise ValidationError("Enter a reason of 1 to 120 characters.")
    products = Product.objects.filter(pk=product_id)
    if delta < 0:
        products = products.filter(stock__gte=-delta)
    else:
        products = products.filter(stock__lte=MAX_STOCK - delta)
    if products.update(stock=F("stock") + delta) != 1:
        raise ValidationError("This adjustment would put stock outside the allowed range.")
    product = Product.objects.get(pk=product_id)
    return Movement.objects.create(product=product, delta=delta, stock_after=product.stock,
                                   reason=reason, created_by=user)


@transaction.atomic
def issue_invoice(*, customer, email, items, user):
    customer = customer.strip()
    if not customer or len(customer) > 120 or not 1 <= len(items) <= 8:
        raise ValidationError("Enter a customer and between 1 and 8 invoice lines.")
    if len({pk for pk, qty in items}) != len(items):
        raise ValidationError("Add each product only once.")
    if any(not isinstance(qty, int) or not 1 <= qty <= MAX_QUANTITY for _, qty in items):
        raise ValidationError("Quantities must be between 1 and 10,000.")
    # Write first so SQLite acquires its transaction write lock before reading stock.
    invoice = Invoice.objects.create(customer=customer, email=email, created_by=user)
    total = Decimal("0")
    for pk, quantity in sorted(items):
        affected = Product.objects.filter(pk=pk, active=True, stock__gte=quantity).update(stock=F("stock") - quantity)
        if affected != 1:
            product = Product.objects.filter(pk=pk).first()
            raise ValidationError(f"{product.name if product else 'This product'} does not have enough available stock.")
        product = Product.objects.get(pk=pk)
        subtotal = product.unit_price * quantity
        total += subtotal
        InvoiceLine.objects.create(invoice=invoice, product=product, product_name=product.name,
                                   sku=product.sku, quantity=quantity, unit_price=product.unit_price, total=subtotal)
        Movement.objects.create(product=product, invoice=invoice, delta=-quantity, stock_after=product.stock,
                                reason=f"Sale {invoice.number}", created_by=user)
    invoice.total = total
    invoice.save(update_fields=["total"])
    return invoice
