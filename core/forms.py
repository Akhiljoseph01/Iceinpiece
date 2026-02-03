from django import forms

from .models import Product, Sale


class StockAddForm(forms.Form):
    product = forms.ModelChoiceField(queryset=Product.objects.filter(is_active=True).order_by('name'))
    quantity = forms.IntegerField(min_value=1)


class CheckoutForm(forms.Form):
    payment_method = forms.ChoiceField(choices=Sale.PaymentMethod.choices)


class ProductCreateForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = [
            'name',
            'kind',
            'selling_price',
            'image',
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'kind': forms.Select(attrs={'class': 'form-select'}),
            'selling_price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'image': forms.ClearableFileInput(attrs={'class': 'form-control'}),
        }
