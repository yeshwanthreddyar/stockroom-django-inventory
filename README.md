# Stockroom | Inventory & Billing

Stockroom is a Django app for a small warehouse or shop. It keeps suppliers, reorder alerts, stock changes, invoices, and sales reports in one staff-only workspace. The home and sign-in screens use original animated SVG illustrations. Motion turns off when your system requests reduced motion.

## Features

| Area | What you can do |
| --- | --- |
| Inventory | Add and edit products, search by SKU, withdraw products from sale without removing history, and filter active items at or below their reorder threshold. |
| Suppliers | Store contacts and ordering notes, and see how many products are linked to a supplier. |
| Stock movements | Record deliveries and corrections with a reason. The audit view shows each change and the resulting quantity. |
| Billing | Issue an INR invoice with up to eight different products and download it as a PDF. Invoice lines preserve the SKU, name, and price used at the time of sale. |
| Sales reports | Compare 7-, 30-, and 90-day totals, inspect revenue by day, and see top products. The chart also has a daily-values table. |
| Access | Sign in or create a pending account. New users cannot see inventory, invoices, PDFs, or reports until an administrator approves them as staff. |

## Run on Windows

Install **Python 3.10 or newer**. Extract the project ZIP and open PowerShell in the folder containing `manage.py`.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver
```

Open <http://127.0.0.1:8000/>. The seed command prints a generated password for the `demo_manager` staff account once. No default password is committed. It won't change existing users or add duplicate demo records if run again.

On macOS/Linux, create the environment with `python3 -m venv .venv` and replace the PowerShell Python path in the remaining commands with `./.venv/bin/python`.

### Walk through the app

1. Sign in with the seeded demo staff account and open **Inventory → Low stock only**. Open **Stock** on an item, add units, and inspect the audit entry.
2. Go to **Invoices → Create invoice**. Use a fictional customer, pick two in-stock items, and issue the invoice. Open **Download PDF** and confirm the quantities and line totals.
3. Check **Reports** to see the sale included in the selected period. Stock levels update when the invoice is issued, not when the PDF is downloaded.
4. To try registration, sign out and select **Register**. The new account remains pending. To approve it locally, create an administrator with `python manage.py createsuperuser` (using the project interpreter), sign in at <http://127.0.0.1:8000/admin/>, and turn on **Staff status** for that registered user. Do not grant superuser status.

## How it works

- `warehouse/services.py`: invoice creation, atomic stock deduction and ledger updates. A conditional database update prevents a sale from taking stock below zero. If any line fails, the invoice, all deductions, and all movements roll back.
- `warehouse/views.py`: protected views and reports. Report totals use Django ORM sums, counts, grouping, and date truncation.
- `warehouse/pdfs.py`: ReportLab makes selectable-text invoice PDFs on demand. The PDF endpoint requires staff access.
- `warehouse/static/warehouse/`: responsive interface styles and progressive enhancement for adding line items. The isometric illustration is an inline SVG in the shared hero template.

## Checks

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
```

Tests cover staff gating, dashboard/list pages, product and supplier edits, stock adjustment, invoice/PDF creation, price snapshots, report totals, and rollback on insufficient stock.

## Scope and deployment

- This is a **single-workspace local demo** with SQLite, not a multi-tenant or accounting-compliance system. No payment gateway, bank integration, tax/compliance calculation, returns, or invoice email delivery is included.
- It records invoiced revenue, not cash receipts. Use fictional customer information. SQLite is intended for the local demo; for a busy deployment, configure a server database and retest concurrency under load.
- For a real deployment, use HTTPS, set `DJANGO_DEBUG=0`, a strong `DJANGO_SECRET_KEY`, and explicit `DJANGO_ALLOWED_HOSTS`. Serve static files via your web stack, add rate limits for authentication/registration, and set backup and retention policies. Do not use `runserver` in production. In debug mode the secret is regenerated on process restart unless you supply one, so sessions may expire after a restart.

## Admin and audit logs

Run `python manage.py migrate`, then open `/admin/` on this project's address.
For a fresh database, use `python manage.py createsuperuser` and enter a unique
password at the hidden prompt.

- **Audit logs > Request and sign-in events** shows route patterns, response
  statuses, sign-ins, sign-outs, and failed sign-ins. Actor IDs match user IDs.
- **Administration > Log entries** shows changes made through Django Admin.
- Both views are read-only and restricted to superusers. The audit table does
  not store passwords, raw URLs, query parameters, form data, or uploads.
  Static files, routine admin reads, historical logs, and external service logs
  are not collected. Manage the audit table's retention with your database.

Open `/admin/logs/` for the separate, searchable audit dashboard. It combines
app requests, authentication events, and Django Admin changes in a single
timeline. Sign in with the same active Django superuser account.
