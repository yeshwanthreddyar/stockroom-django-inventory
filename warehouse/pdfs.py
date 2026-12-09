from io import BytesIO
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def invoice_pdf(invoice):
    """PDF data is canvas text rather than interpreted HTML or template markup."""
    result = BytesIO()
    pdf = canvas.Canvas(result, pagesize=A4)
    width, height = A4
    navy = colors.HexColor("#11243B")
    mint = colors.HexColor("#53E4B2")
    pdf.setTitle(f"Stockroom · {invoice.number}")
    pdf.setFillColor(navy)
    pdf.rect(0, height - 160, width, 160, fill=1, stroke=0)
    pdf.setFillColor(mint)
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(45, height - 52, "S T O C K R O O M")
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 32)
    pdf.drawString(45, height - 95, invoice.number)
    pdf.setFont("Helvetica", 12)
    pdf.drawString(45, height - 122, "Issued " + timezone.localtime(invoice.created_at).strftime("%d %b %Y"))

    def fit(value, max_width, name="Helvetica", size=11):
        if pdf.stringWidth(value, name, size) <= max_width:
            return value
        while value and pdf.stringWidth(value + "...", name, size) > max_width:
            value = value[:-1]
        return value + "..."

    pdf.setFillColor(navy)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(45, height - 196, "BILLED TO")
    pdf.setFont("Helvetica", 11)
    pdf.drawString(45, height - 215, fit(invoice.customer, 500))
    if invoice.email:
        pdf.drawString(45, height - 232, fit(invoice.email, 500))
    y = height - 276
    pdf.setFillColor(navy)
    pdf.roundRect(40, y - 10, width - 80, 31, 6, fill=1, stroke=0)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 10)
    for x, value in [(52, "PRODUCT / SKU"), (303, "QTY"), (375, "UNIT (INR)"), (469, "TOTAL (INR)")]:
        pdf.drawString(x, y, value)
    y -= 35
    for index, line in enumerate(invoice.lines.all()):
        if index % 2 == 0:
            pdf.setFillColor(colors.HexColor("#ECF6F4"))
            pdf.roundRect(40, y - 10, width - 80, 27, 4, fill=1, stroke=0)
        pdf.setFillColor(navy)
        pdf.setFont("Helvetica", 11)
        pdf.drawString(52, y, fit(f"{line.product_name} / {line.sku}", 237))
        pdf.drawRightString(330, y, str(line.quantity))
        pdf.drawRightString(439, y, f"{line.unit_price:,.2f}")
        pdf.drawRightString(542, y, f"{line.total:,.2f}")
        y -= 32
    pdf.setFont("Helvetica-Bold", 15)
    pdf.drawRightString(542, y - 14, f"Total INR {invoice.total:,.2f}")
    pdf.setFont("Helvetica", 9)
    pdf.drawString(45, 49, "Demo commercial invoice. No payment was processed.")
    pdf.showPage()
    pdf.save()
    return result.getvalue()
