import secrets
from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from warehouse.models import Invoice, Product, Supplier
from warehouse.services import adjust_stock, issue_invoice


class Command(BaseCommand):
    help = "Create fictional stock and sales for a local demo."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo seeding is only available when DJANGO_DEBUG=1.")
        users = get_user_model()
        if users.objects.filter(username="demo_manager").exists():
            self.stdout.write("The demo account already exists. No data or permissions were modified.")
            return
        password = secrets.token_urlsafe(15)
        user = users.objects.create_user(username="demo_manager", password=password, is_staff=True)
        desk = Supplier.objects.create(name="Fern & Form Supply", email="team@fern.example",
                                       notes="Fictional catalog supplier for desk accessories.")
        ship = Supplier.objects.create(name="Harbor Packing Co.", email="orders@harbor.example",
                                       notes="Fictional carton and packaging partner.")
        records = [
            ("BOX-240", "Recycled mailer cartons", "180.00", 42, 10, ship),
            ("LAB-050", "Thermal labels, roll", "320.00", 16, 6, ship),
            ("TAP-030", "Kraft packing tape", "115.00", 9, 7, ship),
            ("MAT-320", "Felt desk mat", "590.00", 39, 8, desk),
            ("PEN-012", "Marker set", "240.00", 30, 5, desk),
            ("ORG-110", "Oak cable organizer", "375.00", 7, 6, desk),
        ]
        products = []
        for sku, name, price, count, reorder, supplier in records:
            product = Product.objects.create(supplier=supplier, sku=sku, name=name, unit_price=Decimal(price), reorder_level=reorder)
            movement = adjust_stock(product_id=product.pk, delta=count, reason="Opening stock · demo", user=user)
            type(movement).objects.filter(pk=movement.pk).update(created_at=timezone.now() - timedelta(days=22))
            products.append(product)
        customers = [
            ("Paperplane Studio", "accounts@paperplane.example", 17, [(0, 8), (2, 2)]),
            ("Juniper Workshop", "", 9, [(3, 3), (4, 3)]),
            ("Sunrise Design Lab", "", 4, [(1, 3), (5, 2)]),
            ("Copper Lantern", "team@copper.example", 0, [(0, 4), (2, 2), (4, 1)]),
        ]
        for name, email, offset, rows in customers:
            invoice = issue_invoice(customer=name, email=email,
                                    items=[(products[index].pk, qty) for index, qty in rows], user=user)
            if offset:
                when = timezone.now() - timedelta(days=offset)
                Invoice.objects.filter(pk=invoice.pk).update(created_at=when)
                invoice.movement_set.update(created_at=when)
        self.stdout.write(self.style.SUCCESS("Seeded fictional suppliers, stock, and invoices."))
        self.stdout.write("Username: demo_manager")
        self.stdout.write(f"Generated local demo password: {password}")
