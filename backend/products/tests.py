from decimal import Decimal
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from django.core.cache.backends.locmem import LocMemCache
from rest_framework.parsers import JSONParser
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory

from .views import CreateOrderView, inspect_cart_items
from .serializers import OrderCreateSerializer
from .throttles import OrderIPThrottle, OrderPhoneThrottle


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


class OrderAbuseProtectionTests(SimpleTestCase):
    def payload(self, **changes):
        return {
            "first_name": "Azat",
            "phone": "+99363129586",
            "address": "Ashgabat, street 1",
            "total_price": "20.00",
            "items": [{"product_id": 1, "quantity": 1}],
            **changes,
        }

    def test_valid_customer_order_still_passes_validation(self):
        self.assertTrue(OrderCreateSerializer(data=self.payload()).is_valid())

    def test_fake_phone_and_pentest_markers_are_rejected_before_order_creation(self):
        for changes in (
            {"phone": "+99300000000"},
            {"phone": "+٩٩٣٦٣١٢٩٥٨٦"},
            {"first_name": "SECURITY_TEST_PENTEST"},
            {"address": "TEST_ADDRESS_PENTEST"},
            {"comment": "pentest proof total price check"},
        ):
            with self.subTest(changes=changes):
                request = APIRequestFactory().post("/orders/create/", self.payload(**changes), format="json")
                with patch("products.views.Order.objects.create") as create_order:
                    response = CreateOrderView.as_view()(request)
                self.assertEqual(response.status_code, 400)
                create_order.assert_not_called()

    def test_ip_throttle_ignores_client_supplied_forwarded_for(self):
        request = Request(APIRequestFactory().post("/orders/create/", {}, format="json"))
        request.META["HTTP_X_REAL_IP"] = "198.51.100.20"
        request.META["HTTP_X_FORWARDED_FOR"] = "203.0.113.5"
        key = OrderIPThrottle().get_cache_key(request, None)
        self.assertIn("198.51.100.20", key)
        self.assertNotIn("203.0.113.5", key)

    def test_phone_throttle_normalizes_formats_and_limits_repeats(self):
        throttle = OrderPhoneThrottle()
        throttle.cache = LocMemCache("test-order-phone-throttle", {})
        international = Request(APIRequestFactory().post(
            "/orders/create/", {"phone": "+993 63 12 95 86"}, format="json"
        ), parsers=[JSONParser()])
        national = Request(APIRequestFactory().post(
            "/orders/create/", {"phone": "8 63129586"}, format="json"
        ), parsers=[JSONParser()])
        self.assertEqual(throttle.get_cache_key(international, None), throttle.get_cache_key(national, None))
        for _ in range(5):
            self.assertTrue(throttle.allow_request(international, None))
        self.assertFalse(throttle.allow_request(national, None))
