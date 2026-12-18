from django.contrib import messages
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import DiningTableForm, MenuItemForm, OrderForm, OrderItemForm
from .models import DiningTable, MenuItem, Order, OrderItem


ORDER_TRANSITIONS = {
    Order.Status.OPEN: (Order.Status.PREPARING, Order.Status.CANCELLED),
    Order.Status.PREPARING: (Order.Status.READY, Order.Status.CANCELLED),
    Order.Status.READY: (Order.Status.SERVED, Order.Status.CANCELLED),
    Order.Status.SERVED: (Order.Status.PAID,),
}


def dashboard(request):
    orders = Order.objects.all()
    paid_today = Order.objects.filter(
        status=Order.Status.PAID,
        paid_at__date=timezone.localdate(),
    ).prefetch_related("items")
    context = {
        "open_orders": orders.exclude(status__in=[Order.Status.PAID, Order.Status.CANCELLED]).count(),
        "available_items": MenuItem.objects.filter(is_available=True).count(),
        "active_tables": DiningTable.objects.filter(is_active=True).count(),
        "today_revenue": sum((order.total for order in paid_today), start=0),
        "recent_orders": orders[:8],
    }
    return render(request, "cafe/dashboard.html", context)


def menu_list(request):
    items = MenuItem.objects.all()
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    if query:
        items = items.filter(name__icontains=query)
    if category:
        items = items.filter(category__iexact=category)
    return render(request, "cafe/menu_list.html", {
        "items": items,
        "query": query,
        "category": category,
        "categories": MenuItem.objects.exclude(category="").values_list("category", flat=True).distinct(),
    })


def menu_create(request):
    form = MenuItemForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Menu item created.")
        return redirect("menu_list")
    return render(request, "cafe/menu_form.html", {"form": form, "title": "Add menu item"})


def menu_edit(request, pk):
    item = get_object_or_404(MenuItem, pk=pk)
    form = MenuItemForm(request.POST or None, instance=item)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Menu item updated.")
        return redirect("menu_list")
    return render(request, "cafe/menu_form.html", {"form": form, "title": f"Edit {item.name}"})


def menu_delete(request, pk):
    item = get_object_or_404(MenuItem, pk=pk)
    if request.method == "POST":
        try:
            item.delete()
            messages.success(request, "Menu item deleted.")
        except ProtectedError:
            messages.error(request, "This item is part of an order and cannot be deleted.")
        return redirect("menu_list")
    return render(request, "cafe/confirm_delete.html", {
        "object": item,
        "title": "Delete menu item",
        "cancel_url": "menu_list",
    })


def table_list(request):
    active_table_ids = Order.objects.filter(
        status__in=[Order.Status.OPEN, Order.Status.PREPARING, Order.Status.READY, Order.Status.SERVED],
        table__isnull=False,
    ).values_list("table_id", flat=True)
    tables = DiningTable.objects.all()
    return render(request, "cafe/table_list.html", {
        "tables": tables,
        "active_table_ids": set(active_table_ids),
    })


def table_create(request):
    form = DiningTableForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Table created.")
        return redirect("table_list")
    return render(request, "cafe/table_form.html", {"form": form, "title": "Add table"})


def table_edit(request, pk):
    table = get_object_or_404(DiningTable, pk=pk)
    form = DiningTableForm(request.POST or None, instance=table)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Table updated.")
        return redirect("table_list")
    return render(request, "cafe/table_form.html", {"form": form, "title": f"Edit table {table.number}"})


def table_delete(request, pk):
    table = get_object_or_404(DiningTable, pk=pk)
    if request.method == "POST":
        try:
            table.delete()
            messages.success(request, "Table deleted.")
        except ProtectedError:
            messages.error(request, "This table has order history and cannot be deleted.")
        return redirect("table_list")
    return render(request, "cafe/confirm_delete.html", {
        "object": table,
        "title": "Delete table",
        "cancel_url": "table_list",
    })


def order_list(request):
    orders = Order.objects.select_related("table").all()
    status = request.GET.get("status", "")
    if status in Order.Status.values:
        orders = orders.filter(status=status)
    return render(request, "cafe/order_list.html", {
        "orders": orders,
        "selected_status": status,
        "statuses": Order.Status.choices,
    })


def order_create(request):
    form = OrderForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        order = form.save()
        messages.success(request, f"Order #{order.pk} created. Add items to complete it.")
        return redirect("order_detail", pk=order.pk)
    return render(request, "cafe/order_form.html", {"form": form, "title": "Create order"})


def order_detail(request, pk):
    order = get_object_or_404(
        Order.objects.select_related("table").prefetch_related("items__menu_item"), pk=pk
    )
    item_form = OrderItemForm()
    return render(request, "cafe/order_detail.html", {
        "order": order,
        "item_form": item_form,
        "next_statuses": ORDER_TRANSITIONS.get(order.status, ()),
    })


@require_POST
def order_add_item(request, pk):
    order = get_object_or_404(Order, pk=pk)
    if order.status != Order.Status.OPEN:
        messages.error(request, "Items can only be added to an open order.")
        return redirect("order_detail", pk=pk)
    form = OrderItemForm(request.POST)
    if form.is_valid():
        line = form.save(commit=False)
        line.order = order
        line.unit_price = line.menu_item.price
        line.save()
        messages.success(request, "Item added to the order.")
    else:
        messages.error(request, "Choose an available menu item and a quantity of at least one.")
    return redirect("order_detail", pk=pk)


@require_POST
def order_remove_item(request, pk, item_pk):
    order = get_object_or_404(Order, pk=pk)
    item = get_object_or_404(OrderItem, pk=item_pk, order=order)
    if order.status != Order.Status.OPEN:
        messages.error(request, "Items can only be removed from an open order.")
    else:
        item.delete()
        messages.success(request, "Item removed.")
    return redirect("order_detail", pk=pk)


@require_POST
def order_transition(request, pk):
    order = get_object_or_404(Order, pk=pk)
    next_status = request.POST.get("status")
    allowed = ORDER_TRANSITIONS.get(order.status, ())
    if next_status not in allowed:
        messages.error(request, "That order status change is not allowed.")
    elif next_status != Order.Status.CANCELLED and not order.items.exists():
        messages.error(request, "Add at least one item before progressing the order.")
    else:
        order.status = next_status
        if next_status == Order.Status.PAID:
            order.paid_at = timezone.now()
            order.save(update_fields=["status", "paid_at", "updated_at"])
        else:
            order.save(update_fields=["status", "updated_at"])
        messages.success(request, f"Order #{order.pk} marked {order.get_status_display().lower()}.")
    return redirect("order_detail", pk=pk)
