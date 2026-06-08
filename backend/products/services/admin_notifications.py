import json
import logging

from django.conf import settings

from products.models import WebPushSubscription

logger = logging.getLogger(__name__)


def build_order_notification_payload(order):
    return {
        "title": f"Новый заказ #{order.id}",
        "body": f"{order.first_name} | {order.phone} | {order.total_price} man",
        "url": f"/admin/products/order/{order.id}/change/",
    }


def send_web_push(subscription, payload):
    if not (
        settings.WEB_PUSH_VAPID_PUBLIC_KEY
        and settings.WEB_PUSH_VAPID_PRIVATE_KEY
        and settings.WEB_PUSH_VAPID_SUBJECT
    ):
        logger.warning("Admin web push skipped: VAPID settings are not configured")
        return False

    try:
        from pywebpush import WebPushException, webpush
    except ImportError:
        logger.warning("pywebpush is not installed; admin push notification skipped")
        return False

    subscription_info = {
        "endpoint": subscription.endpoint,
        "keys": {
            "p256dh": subscription.p256dh,
            "auth": subscription.auth,
        },
    }

    try:
        webpush(
            subscription_info=subscription_info,
            data=json.dumps(payload, ensure_ascii=False),
            vapid_private_key=settings.WEB_PUSH_VAPID_PRIVATE_KEY,
            vapid_claims={"sub": settings.WEB_PUSH_VAPID_SUBJECT},
            timeout=10,
        )
        return True
    except WebPushException as error:
        status_code = getattr(getattr(error, "response", None), "status_code", None)
        if status_code in (404, 410):
            subscription.is_active = False
            subscription.save(update_fields=["is_active", "updated_at"])
        logger.warning("Admin web push failed: %s", error)
        return False
    except Exception as error:
        logger.warning("Admin web push failed: %s", error)
        return False


def notify_admins_new_order(order):
    try:
        payload = build_order_notification_payload(order)
        subscriptions = WebPushSubscription.objects.filter(
            is_active=True,
            user__is_staff=True,
        )

        sent = 0
        for subscription in subscriptions:
            if send_web_push(subscription, payload):
                sent += 1

        logger.info(
            "Admin order notification processed: order_id=%s subscriptions=%s sent=%s",
            order.id,
            subscriptions.count(),
            sent,
        )
        return sent
    except Exception as error:
        logger.warning("Admin order notification skipped: %s", error)
        return 0
