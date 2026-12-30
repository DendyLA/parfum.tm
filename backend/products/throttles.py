import ipaddress
from hashlib import sha256
from hmac import new as hmac_new

from django.conf import settings
from rest_framework.throttling import SimpleRateThrottle


class OrderIPThrottle(SimpleRateThrottle):
    """A soft burst limit for the public order endpoint.

    Nginx overwrites X-Real-IP with the connecting address. Do not use the
    client-supplied X-Forwarded-For chain for this limit.
    """

    scope = "order_ip"
    rate = "30/min"

    def get_cache_key(self, request, view):
        for value in (request.META.get("HTTP_X_REAL_IP"), request.META.get("REMOTE_ADDR")):
            try:
                address = str(ipaddress.ip_address(value))
            except (TypeError, ValueError):
                continue
            return self.cache_format % {"scope": self.scope, "ident": address}
        return None


class OrderPhoneThrottle(SimpleRateThrottle):
    """Limit repeated submissions for one phone, independent of IP address."""

    scope = "order_phone"
    rate = "5/hour"

    def get_cache_key(self, request, view):
        phone = request.data.get("phone") if isinstance(request.data, dict) else None
        if not isinstance(phone, str):
            return None
        digits = "".join(character for character in phone if character in "0123456789")
        if len(digits) < 5:
            return None
        if digits.startswith("993"):
            digits = digits[3:]
        elif len(digits) == 9 and digits.startswith("8"):
            digits = digits[1:]
        # Keep the raw phone out of the cache key.
        ident = hmac_new(settings.SECRET_KEY.encode(), digits.encode("ascii"), sha256).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": ident}
