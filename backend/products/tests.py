from decimal import Decimal
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.test import APIRequestFactory

from .views import CreateOrderView, inspect_cart_items


class CartAvailabilityTests(SimpleTestCase):
    def inspect(self, items, products, variations=()):
        with (
            patch("products.views.Product.objects.filter", return_value=products),
            patch("products.views.ProductVariation.objects.filter", return_value=variations),
        ):
            statuses, _, _ = inspect_cart_items(items)
        return statuses

    def test_rejects_product_that_went_out_of_stock(self):
        product = SimpleNamespace(id=1, count=0, price=Decimal("20.00"), discount_price=None)
        statuses = self.inspect([{"product_id": 1, "variation_id": None, "quantity": 1}], [product])

        self.assertFalse(statuses[0]["available"])
        self.assertEqual(statuses[0]["reason"], "out_of_stock")

    def test_checks_combined_quantity_across_variations(self):
        product = SimpleNamespace(id=1, count=1, price=Decimal("20.00"), discount_price=None)
        variations = [
            SimpleNamespace(id=2, product_id=1, is_active=True),
            SimpleNamespace(id=3, product_id=1, is_active=True),
        ]
        items = [
            {"product_id": 1, "variation_id": 2, "quantity": 1},
            {"product_id": 1, "variation_id": 3, "quantity": 1},
        ]

        statuses = self.inspect(items, [product], variations)

        self.assertTrue(all(status["reason"] == "insufficient_stock" for status in statuses))

    def test_rejects_inactive_variation(self):
        product = SimpleNamespace(id=1, count=5, price=Decimal("20.00"), discount_price=None)
        variation = SimpleNamespace(id=2, product_id=1, is_active=False)

        statuses = self.inspect([{"product_id": 1, "variation_id": 2, "quantity": 1}], [product], [variation])

        self.assertFalse(statuses[0]["available"])
        self.assertEqual(statuses[0]["reason"], "variation_unavailable")

    def test_order_is_not_created_when_stock_has_run_out(self):
        request = APIRequestFactory().post("/orders/create/", {
            "first_name": "Test",
            "phone": "12345678",
            "address": "Test address",
            "total_price": "20.00",
            "items": [{"product_id": 1, "quantity": 1}],
        }, format="json")
        unavailable = [{
            "product_id": 1,
            "variation_id": None,
            "available": False,
            "available_quantity": 0,
            "price": "20.00",
            "reason": "out_of_stock",
        }]

        with (
            patch("products.views.transaction.atomic", return_value=nullcontext()),
            patch("products.views.inspect_cart_items", return_value=(unavailable, {}, {})),
            patch("products.views.Order.objects.create") as create_order,
        ):
            response = CreateOrderView.as_view()(request)

        self.assertEqual(response.status_code, 400)
        create_order.assert_not_called()
