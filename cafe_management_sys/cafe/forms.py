from django import forms

from .models import DiningTable, MenuItem, Order, OrderItem


class BootstrapModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                css_class = "form-check-input"
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                css_class = "form-select"
            else:
                css_class = "form-control"
            existing = widget.attrs.get("class", "")
            widget.attrs["class"] = f"{existing} {css_class}".strip()


class MenuItemForm(BootstrapModelForm):
    class Meta:
        model = MenuItem
        fields = ["name", "category", "description", "price", "is_available"]


class DiningTableForm(BootstrapModelForm):
    class Meta:
        model = DiningTable
        fields = ["number", "capacity", "is_active"]


class OrderForm(BootstrapModelForm):
    class Meta:
        model = Order
        fields = ["table", "customer_name"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        occupied = Order.objects.filter(
            status__in=[
                Order.Status.OPEN,
                Order.Status.PREPARING,
                Order.Status.READY,
                Order.Status.SERVED,
            ],
            table__isnull=False,
        ).values_list("table_id", flat=True)
        self.fields["table"].queryset = DiningTable.objects.filter(
            is_active=True
        ).exclude(pk__in=occupied)
        self.fields["table"].required = False


class OrderItemForm(BootstrapModelForm):
    class Meta:
        model = OrderItem
        fields = ["menu_item", "quantity"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["menu_item"].queryset = MenuItem.objects.filter(is_available=True)
