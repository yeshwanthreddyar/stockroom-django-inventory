from datetime import timedelta
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_safe
from functools import wraps
from .forms import InvoiceForm, LineFormSet, ProductForm, StockForm, SupplierForm
from .models import Invoice, InvoiceLine, Movement, Product, Supplier
from .pdfs import invoice_pdf
from .services import adjust_stock, issue_invoice


def staff(view):
    @login_required
    @wraps(view)
    def checked(request, *args, **kwargs):
        if not request.user.is_staff:
            return redirect("warehouse:pending")
        return view(request, *args, **kwargs)
    return checked


@staff
@require_safe
def dashboard(request):
    products = Product.objects.filter(active=True)
    low = products.filter(stock__lte=F("reorder_level")).select_related("supplier")
    text = {"products_count": products.count(), "low_count": low.count(),
            "units": products.aggregate(value=Sum("stock", default=0))["value"],
            "revenue": Invoice.objects.filter(created_at__date__gte=timezone.localdate() - timedelta(days=29))
                         .aggregate(value=Sum("total", default=Decimal("0")))["value"]}
    return render(request, "warehouse/dashboard.html", {**text, "low": low[:5], "recent": Invoice.objects.all()[:5]})


@staff
@require_safe
def products(request):
    q = request.GET.get("q", "").strip()[:100]
    low = request.GET.get("low") == "1"
    rows = Product.objects.select_related("supplier")
    if q:
        rows = rows.filter(Q(name__icontains=q) | Q(sku__icontains=q) | Q(supplier__name__icontains=q))
    if low:
        rows = rows.filter(active=True, stock__lte=F("reorder_level"))
    return render(request, "warehouse/products.html", {"rows": Paginator(rows, 20).get_page(request.GET.get("page")),
                                                         "q": q, "low": low})


@staff
@require_http_methods(["GET", "POST"])
def product_edit(request, pk=None):
    product = get_object_or_404(Product, pk=pk) if pk is not None else None
    form = ProductForm(request.POST if request.method == "POST" else None, instance=product)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Product saved.")
        return redirect("warehouse:products")
    return render(request, "warehouse/edit.html", {"form": form, "title": "Edit product" if product else "New product",
                  "description": "Set the current price and reorder threshold. Record stock separately for an audit trail.",
                  "section": "Inventory", "back": "warehouse:products"})


@staff
@require_http_methods(["GET", "POST"])
def stock(request, pk):
    product = get_object_or_404(Product.objects.select_related("supplier"), pk=pk)
    form = StockForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            adjust_stock(product_id=product.pk, user=request.user, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error("delta", exc)
        else:
            messages.success(request, f"Stock updated for {product.name}.")
            return redirect("warehouse:stock", pk=pk)
    return render(request, "warehouse/stock.html", {"product": product, "form": form, "movements": product.movements.all()[:20]})


@staff
@require_safe
def suppliers(request):
    rows = Supplier.objects.annotate(product_count=Count("products")).order_by("name")
    return render(request, "warehouse/suppliers.html", {"rows": Paginator(rows, 20).get_page(request.GET.get("page"))})


@staff
@require_http_methods(["GET", "POST"])
def supplier_edit(request, pk=None):
    supplier = get_object_or_404(Supplier, pk=pk) if pk is not None else None
    form = SupplierForm(request.POST if request.method == "POST" else None, instance=supplier)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Supplier saved.")
        return redirect("warehouse:suppliers")
    return render(request, "warehouse/edit.html", {"form": form, "title": "Edit supplier" if supplier else "New supplier",
                  "description": "Keep supplier contact details and ordering notes in one place.",
                  "section": "Suppliers", "back": "warehouse:suppliers"})


@staff
@require_safe
def invoices(request):
    q = request.GET.get("q", "").strip()[:100]
    rows = Invoice.objects.all()
    if q:
        if q.upper().startswith("INV-") and q[4:].isdigit() and len(q[4:]) <= 12:
            rows = rows.filter(pk=int(q[4:]))
        else:
            rows = rows.filter(Q(customer__icontains=q) | Q(email__icontains=q))
    return render(request, "warehouse/invoices.html", {"rows": Paginator(rows, 20).get_page(request.GET.get("page")), "q": q})


@staff
@require_http_methods(["GET", "POST"])
def invoice_new(request):
    data = request.POST if request.method == "POST" else None
    form = InvoiceForm(data)
    lines = LineFormSet(data, prefix="items")
    if request.method == "POST" and form.is_valid() and lines.is_valid():
        items = [(f.cleaned_data["product"].pk, f.cleaned_data["quantity"]) for f in lines
                 if f.cleaned_data.get("product") and not f.cleaned_data.get("DELETE")]
        try:
            invoice = issue_invoice(user=request.user, items=items, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            messages.success(request, f"{invoice.number} issued. Stock updated.")
            return redirect("warehouse:invoice", pk=invoice.pk)
    return render(request, "warehouse/invoice_new.html", {"form": form, "lines": lines})


@staff
@require_safe
def invoice(request, pk):
    row = get_object_or_404(Invoice.objects.prefetch_related("lines"), pk=pk)
    return render(request, "warehouse/invoice.html", {"invoice": row})


@staff
@require_safe
def invoice_download(request, pk):
    row = get_object_or_404(Invoice.objects.prefetch_related("lines"), pk=pk)
    response = HttpResponse(invoice_pdf(row), content_type="application/pdf")
    response.headers["Content-Disposition"] = f'attachment; filename="{row.number}.pdf"'
    response.headers["Cache-Control"] = "private, no-store"
    return response


@staff
@require_safe
def reports(request):
    days = {"7": 7, "30": 30, "90": 90}.get(request.GET.get("days"), 30)
    today = timezone.localdate()
    start = today - timedelta(days=days - 1)
    window = Invoice.objects.filter(created_at__date__range=(start, today))
    totals = window.aggregate(number=Count("pk"), revenue=Sum("total", default=Decimal("0")))
    invoice_lines = InvoiceLine.objects.filter(invoice__in=window)
    totals["units"] = invoice_lines.aggregate(value=Sum("quantity", default=0))["value"]
    hourly = window.annotate(day=TruncDate("created_at")).values("day").annotate(revenue=Sum("total")).order_by("day")
    by_day = {row["day"]: row["revenue"] for row in hourly}
    max_revenue = max(by_day.values(), default=Decimal("1")) or Decimal("1")
    chart = [{"day": date, "value": by_day.get(date, 0), "percent": round(100 * by_day.get(date, 0) / max_revenue)}
             for date in (start + timedelta(days=index) for index in range(days))]
    leaders = (invoice_lines.values("product_id", "product__sku", "product__name")
               .annotate(units=Sum("quantity"), revenue=Sum("total")).order_by("-revenue", "product__sku"))[:12]
    return render(request, "warehouse/reports.html", {"days": days, "start": start, "today": today,
                  "totals": totals, "chart": chart, "leaders": leaders})


@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("warehouse:dashboard")
    form = UserCreationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("warehouse:pending")
    return render(request, "warehouse/register.html", {"form": form})


@login_required
@require_safe
def pending(request):
    if request.user.is_staff:
        return redirect("warehouse:dashboard")
    return render(request, "warehouse/pending.html")
