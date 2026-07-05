import time

from django.core.cache import cache
from django.http import JsonResponse

RATE_LIMIT_MAX_REQUESTS = 60
RATE_LIMIT_WINDOW_SECONDS = 60


class RateLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        identifier = self._get_identifier(request)
        window = int(time.time() // RATE_LIMIT_WINDOW_SECONDS)
        cache_key = f"ratelimit:{identifier}:{window}"

        request_count = cache.get(cache_key)
        if request_count is None:
            cache.set(cache_key, 1, timeout=RATE_LIMIT_WINDOW_SECONDS)
        elif request_count >= RATE_LIMIT_MAX_REQUESTS:
            return JsonResponse(
                {"detail": "Rate limit exceeded. Maksimal 60 request per menit."},
                status=429,
            )
        else:
            cache.incr(cache_key)

        return self.get_response(request)

    def _get_identifier(self, request):
        forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        return request.META.get("REMOTE_ADDR", "unknown")