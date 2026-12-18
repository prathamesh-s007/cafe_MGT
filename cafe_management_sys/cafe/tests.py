from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from .models import DiningTable, MenuItem, Order, OrderItem


class CafeWorkflowTests(TestCase):
    def setUp(self):
        self.item = MenuItem.objects.create(name="Latte", category="Coffee", price=Decimal("4.50"))
        self.table = DiningTable.objects.create(number=1, capacity=2)

    def test_order_can_be_created_priced_and_progressed(self):
        response = self.client.post(reverse("order_create"), {
            "customer_name": "Avery",
            "table": self.table.pk,
        })
        order = Order.objects.get()
        self.assertRedirects(response, reverse("order_detail", args=[order.pk]))

        response = self.client.post(reverse("order_add_item", args=[order.pk]), {
            "menu_item": self.item.pk,
            "quantity": 2,
        })
        self.assertRedirects(response, reverse("order_detail", args=[order.pk]))
        line = order.items.get()
        self.assertEqual(line.unit_price, Decimal("4.50"))
        self.assertEqual(order.total, Decimal("9.00"))

        response = self.client.post(reverse("order_transition", args=[order.pk]), {
            "status": Order.Status.PREPARING,
        })
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PREPARING)
        self.assertRedirects(response, reverse("order_detail", args=[order.pk]))

    def test_order_cannot_progress_without_items_or_skip_a_status(self):
        order = Order.objects.create()
        response = self.client.post(reverse("order_transition", args=[order.pk]), {
            "status": Order.Status.PREPARING,
        })
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.OPEN)
        self.assertRedirects(response, reverse("order_detail", args=[order.pk]))

        OrderItem.objects.create(
            order=order, menu_item=self.item, quantity=1, unit_price=self.item.price
        )
        self.client.post(reverse("order_transition", args=[order.pk]), {
            "status": Order.Status.READY,
        })
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.OPEN)

    def test_table_cannot_be_assigned_to_two_active_orders(self):
        Order.objects.create(table=self.table)
        response = self.client.post(reverse("order_create"), {
            "customer_name": "Second guest",
            "table": self.table.pk,
        })
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(response.status_code, 200)

    def test_menu_item_price_is_snapshotted_on_order_line(self):
        order = Order.objects.create()
        self.client.post(reverse("order_add_item", args=[order.pk]), {
            "menu_item": self.item.pk,
            "quantity": 1,
        })
        self.item.price = Decimal("5.00")
        self.item.save()
        self.assertEqual(order.items.get().unit_price, Decimal("4.50"))

    def test_paid_order_records_payment_time_and_revenue_uses_quantities(self):
        order = Order.objects.create(table=self.table)
        OrderItem.objects.create(
            order=order, menu_item=self.item, quantity=2, unit_price=Decimal("4.50")
        )
        for status in (
            Order.Status.PREPARING,
            Order.Status.READY,
            Order.Status.SERVED,
            Order.Status.PAID,
        ):
            self.client.post(reverse("order_transition", args=[order.pk]), {"status": status})
        order.refresh_from_db()
        self.assertIsNotNone(order.paid_at)

        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.context["today_revenue"], Decimal("9.00"))

    def test_main_pages_render(self):
        for name in (
            "dashboard",
            "menu_list",
            "menu_create",
            "table_list",
            "table_create",
            "order_list",
            "order_create",
        ):
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "bootstrap@5.3.3")
