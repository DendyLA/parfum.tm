import json

from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from .models import WebPushSubscription


@staff_member_required
@ensure_csrf_cookie
@require_GET
def admin_push_config(request):
    return JsonResponse({
        "enabled": bool(settings.WEB_PUSH_VAPID_PUBLIC_KEY),
        "publicKey": settings.WEB_PUSH_VAPID_PUBLIC_KEY,
        "staff": request.user.is_staff,
    })


@staff_member_required
@csrf_protect
@require_POST
def admin_push_subscribe(request):
    try:
        payload = json.loads(request.body.decode("utf-8"))
        keys = payload.get("keys") or {}
        endpoint = payload["endpoint"]
        p256dh = keys["p256dh"]
        auth = keys["auth"]
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        return JsonResponse({"success": False, "error": "Invalid subscription"}, status=400)

    subscription, created = WebPushSubscription.objects.update_or_create(
        endpoint=endpoint,
        defaults={
            "user": request.user,
            "p256dh": p256dh,
            "auth": auth,
            "user_agent": request.META.get("HTTP_USER_AGENT", ""),
            "is_active": True,
        }
    )
    return JsonResponse({
        "success": True,
        "id": subscription.id,
        "created": created,
    })


@require_GET
def admin_push_service_worker(request):
    script = """
self.addEventListener("push", function(event) {
  var data = {};
  if (event.data) {
    try {
      data = event.data.json();
    } catch (error) {
      data = { title: "Parfum TM", body: event.data.text() };
    }
  }

  var title = data.title || "Parfum TM";
  var options = {
    body: data.body || "Новое уведомление",
    icon: "/static/products/img/logo.svg",
    badge: "/static/products/img/logo.svg",
    data: {
      url: data.url || "/admin/products/order/"
    }
  };

  event.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener("notificationclick", function(event) {
  event.notification.close();
  var url = event.notification.data && event.notification.data.url
    ? event.notification.data.url
    : "/admin/products/order/";

  event.waitUntil(clients.openWindow(url));
});
"""
    return HttpResponse(script, content_type="application/javascript")
