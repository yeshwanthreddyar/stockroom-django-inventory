from django import forms
from django.forms import BaseFormSet, formset_factory
from .models import Product, Supplier
from .services import MAX_QUANTITY


class SupplierForm(forms.ModelForm):
    class Meta:
        model = Supplier
        fields = ["name", "email", "phone", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "sku", "supplier", "unit_price", "reorder_level", "active"]

    def clean_sku(self):
        return self.cleaned_data["sku"].strip().upper()


class StockForm(forms.Form):
    delta = forms.IntegerField(label="Units to add or remove", min_value=-MAX_QUANTITY, max_value=MAX_QUANTITY)
    reason = forms.CharField(max_length=120, widget=forms.TextInput(attrs={"placeholder": "e.g. Supplier shipment"}))

    def clean_delta(self):
        value = self.cleaned_data["delta"]
        if not value:
            raise forms.ValidationError("Stock change cannot be zero.")
        return value


class InvoiceForm(forms.Form):
    customer = forms.CharField(label="Customer name", max_length=120)
    email = forms.EmailField(label="Customer email (optional)", required=False)


class ProductPicker(forms.ModelChoiceField):
    def label_from_instance(self, p):
        return f"{p.sku} · {p.name} · ₹{p.unit_price} · {p.stock} available"


class LineForm(forms.Form):
    product = ProductPicker(queryset=Product.objects.none())
    quantity = forms.IntegerField(min_value=1, max_value=MAX_QUANTITY)

    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        self.fields["product"].queryset = Product.objects.filter(active=True, stock__gt=0)


class LinesBase(BaseFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return
        ids = [f.cleaned_data["product"].pk for f in self.forms if f.cleaned_data.get("product") and not f.cleaned_data.get("DELETE")]
        if len(set(ids)) != len(ids):
            raise forms.ValidationError("Add each product only once.")


LineFormSet = formset_factory(LineForm, formset=LinesBase, extra=1, min_num=1, max_num=8,
                              validate_min=True, validate_max=True, absolute_max=16, can_delete=True)
