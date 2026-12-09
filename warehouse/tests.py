from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from .models import Invoice, InvoiceLine, Movement, Product, Supplier
from .services import adjust_stock, issue_invoice


class WorkspaceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user("staff", password="Random-fixture-65&", is_staff=True)
        cls.supplier = Supplier.objects.create(name="Example Source")
        cls.a = Product.objects.create(name="Test Cartons", supplier=cls.supplier, sku="A-1",
                                       stock=9, reorder_level=2, unit_price=Decimal("22.40"))
        cls.b = Product.objects.create(name="Test Labels", supplier=cls.supplier, sku="B-1",
                                       stock=1, reorder_level=2, unit_price=Decimal("11.50"))

    def setUp(self):
        self.client.force_login(self.staff)

    def form_data(self, items, **extras):
        data = {"customer": "Demo Customer", "email": "demo@example.com", "items-TOTAL_FORMS": len(items),
                "items-INITIAL_FORMS": 0, "items-MIN_NUM_FORMS": 1, "items-MAX_NUM_FORMS": 8}
        for i, (product, qty) in enumerate(items):
            data[f"items-{i}-product"] = product.pk
            data[f"items-{i}-quantity"] = qty
        return data | extras

    def test_pages_and_low_stock_filter(self):
        for name in ("dashboard", "products", "suppliers", "invoices", "reports", "invoice_new", "product_new", "supplier_new"):
            self.assertEqual(self.client.get(reverse(f"warehouse:{name}")).status_code, 200, name)
        self.assertContains(self.client.get(reverse("warehouse:dashboard")), "Test Labels")
        response = self.client.get(reverse("warehouse:products"), {"low": 1})
        self.assertContains(response, "Test Labels")
        self.assertNotContains(response, "Test Cartons")

    def test_supplier_and_product_can_be_added_and_edited(self):
        url = reverse("warehouse:supplier_new")
        self.assertRedirects(self.client.post(url, {"name": "Another Supplier", "email": "buy@example.com"}),
                             reverse("warehouse:suppliers"))
        supplier = Supplier.objects.get(name="Another Supplier")
        url = reverse("warehouse:product_new")
        body = {"name": "Tape", "sku": "tap-1", "supplier": supplier.pk, "unit_price": "20.00",
                "reorder_level": 5, "active": "on"}
        self.assertRedirects(self.client.post(url, body), reverse("warehouse:products"))
        p = Product.objects.get(sku="TAP-1")
        self.assertEqual(p.stock, 0)
        self.assertRedirects(self.client.post(reverse("warehouse:product_edit", args=[p.pk]), body | {"name": "Packing tape"}),
                             reverse("warehouse:products"))
        p.refresh_from_db()
        self.assertEqual(p.name, "Packing tape")

    def test_invoice_workflow_creates_pdf_and_audit_with_price_snapshots(self):
        response = self.client.post(reverse("warehouse:invoice_new"), self.form_data([(self.a, 2), (self.b, 1)]))
        invoice = Invoice.objects.get()
        self.assertRedirects(response, reverse("warehouse:invoice", args=[invoice.pk]))
        detail = self.client.get(reverse("warehouse:invoice", args=[invoice.pk]))
        self.assertContains(detail, "56.30")
        self.assertEqual(invoice.total, Decimal("56.30"))
        self.assertEqual(list(invoice.lines.values_list("quantity", flat=True)), [2, 1])
        self.assertEqual(Movement.objects.filter(invoice=invoice).count(), 2)
        self.a.refresh_from_db()
        self.b.refresh_from_db()
        self.assertEqual((self.a.stock, self.b.stock), (7, 0))
        Product.objects.filter(pk=self.a.pk).update(name="Changed", unit_price=33)
        self.assertEqual(invoice.lines.get(product=self.a).product_name, "Test Cartons")
        self.assertEqual(invoice.lines.get(product=self.a).unit_price, Decimal("22.40"))
        pdf = self.client.get(reverse("warehouse:invoice_download", args=[invoice.pk]))
        self.assertEqual(pdf.headers["Content-Type"], "application/pdf")
        self.assertEqual(pdf.headers["Cache-Control"], "private, no-store")
        self.assertTrue(pdf.content.startswith(b"%PDF-"))
        reports = self.client.get(reverse("warehouse:reports"), {"days": 7})
        self.assertEqual(reports.context["totals"], {"number": 1, "revenue": Decimal("56.30"), "units": 3})

    def test_second_product_failure_rolls_back_first_update_and_ledger(self):
        response = self.client.post(reverse("warehouse:invoice_new"), self.form_data([(self.a, 3), (self.b, 2)]))
        self.assertContains(response, "does not have enough available stock")
        self.a.refresh_from_db()
        self.b.refresh_from_db()
        self.assertEqual((self.a.stock, self.b.stock), (9, 1))
        self.assertFalse(Invoice.objects.exists())
        self.assertFalse(Movement.objects.exists())
        self.assertFalse(InvoiceLine.objects.exists())

    def test_duplicates_and_negative_adjustments(self):
        url = reverse("warehouse:invoice_new")
        self.assertContains(self.client.post(url, self.form_data([(self.a, 1), (self.a, 2)])), "Add each product only once.")
        stock = reverse("warehouse:stock", args=[self.a.pk])
        self.assertContains(self.client.post(stock, {"delta": -99, "reason": "Demo correction"}),
                            "outside the allowed range")
        self.assertRedirects(self.client.post(stock, {"delta": 5, "reason": "Counter check"}), stock)
        self.a.refresh_from_db()
        self.assertEqual(self.a.stock, 14)
        self.assertEqual(Movement.objects.get().stock_after, 14)

    def test_register_requires_staff_approval_for_read_and_write(self):
        browser = Client()
        login_url = reverse("login")
        self.assertEqual(browser.get(login_url).status_code, 200)
        self.assertEqual(browser.get(reverse("warehouse:register")).status_code, 200)
        self.assertRedirects(browser.get(reverse("warehouse:products")), login_url + "?next=/inventory/")
        pending = reverse("warehouse:pending")
        password = "Novel&Wisteria47-example"
        result = browser.post(reverse("warehouse:register"), {"username": "visitor", "password1": password, "password2": password})
        self.assertRedirects(result, pending)
        self.assertFalse(get_user_model().objects.get(username="visitor").is_staff)
        self.assertRedirects(browser.get(reverse("warehouse:products")), pending)
        self.assertRedirects(browser.get(reverse("warehouse:invoice_download", args=[1])), pending)
        self.assertRedirects(browser.post(reverse("warehouse:product_new"), {"name": "Unauthorised"}), pending)
        self.assertContains(browser.get(pending), "Access pending")
        self.assertNotContains(browser.get(pending), self.a.name)
        self.assertFalse(Product.objects.filter(name="Unauthorised").exists())
        browser.logout()
        self.assertRedirects(browser.post(login_url, {"username": "visitor", "password": password}),
                             reverse("warehouse:dashboard"), fetch_redirect_response=False)

    def test_issued_invoice_cannot_oversell_last_unit(self):
        issue_invoice(customer="First", email="", items=[(self.b.pk, 1)], user=self.staff)
        from django.core.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            issue_invoice(customer="Second", email="", items=[(self.b.pk, 1)], user=self.staff)
        self.b.refresh_from_db()
        self.assertEqual(self.b.stock, 0)
        self.assertEqual(Invoice.objects.count(), 1)
