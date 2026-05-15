import hashlib
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.http import HttpResponse, JsonResponse
from django.utils.text import get_valid_filename

MAX_PROOF_UPLOAD_SIZE = 5 * 1024 * 1024
MAX_IMAGE_UPLOAD_SIZE = 3 * 1024 * 1024

IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
PROOF_EXTENSIONS = IMAGE_EXTENSIONS | {'.pdf'}

IMAGE_CONTENT_TYPES = {'image/jpeg', 'image/png', 'image/webp'}
PROOF_CONTENT_TYPES = IMAGE_CONTENT_TYPES | {'application/pdf'}


def _client_ip(request):
    forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if forwarded_for:
        return forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', 'unknown')


def rate_limit_response(request, scope, *, limit=20, window=300):
    """Small dependency-free POST rate limiter backed by Django's cache.

    It is intentionally conservative: only POST requests are counted, and the
    cache key uses a hashed client IP plus a logical scope such as `login` or
    `payment-proof`.
    """
    if request.method != 'POST':
        return None

    ip_hash = hashlib.sha256(_client_ip(request).encode('utf-8')).hexdigest()[:24]
    key = f'bv:ratelimit:{scope}:{ip_hash}'
    created = cache.add(key, 1, timeout=window)
    if created:
        return None

    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=window)
        return None

    if count <= limit:
        return None

    message = 'Too many requests. Please wait a few minutes before trying again.'
    wants_json = (
        request.headers.get('x-requested-with') == 'XMLHttpRequest'
        or 'application/json' in request.headers.get('accept', '')
    )
    if wants_json:
        return JsonResponse({'ok': False, 'message': message}, status=429)
    return HttpResponse(message, status=429)


def _file_head(uploaded_file, size=16):
    if not uploaded_file:
        return b''
    try:
        position = uploaded_file.tell()
    except (AttributeError, OSError):
        position = None
    try:
        uploaded_file.seek(0)
        return uploaded_file.read(size)
    finally:
        if position is not None:
            try:
                uploaded_file.seek(position)
            except (AttributeError, OSError):
                pass


def validate_uploaded_file(uploaded_file, *, allowed_extensions, allowed_content_types, max_size, label='File'):
    """Validate extension, size and basic content signature for uploaded files."""
    if not uploaded_file:
        return uploaded_file

    original_name = Path(uploaded_file.name or '').name
    safe_name = get_valid_filename(original_name)
    extension = Path(safe_name).suffix.lower()

    if extension not in allowed_extensions:
        allowed = ', '.join(sorted(allowed_extensions))
        raise ValidationError(f'{label} type is not allowed. Use: {allowed}.')

    if uploaded_file.size and uploaded_file.size > max_size:
        max_mb = max_size // (1024 * 1024)
        raise ValidationError(f'{label} is too large. Maximum size is {max_mb}MB.')

    content_type = (getattr(uploaded_file, 'content_type', '') or '').lower()
    if content_type and content_type not in allowed_content_types:
        raise ValidationError(f'{label} content type is not allowed.')

    head = _file_head(uploaded_file, 16)
    if extension == '.pdf' and head and not head.startswith(b'%PDF'):
        raise ValidationError(f'{label} must be a valid PDF file.')
    if extension in {'.jpg', '.jpeg'} and head and not head.startswith(b'\xff\xd8\xff'):
        raise ValidationError(f'{label} must be a valid JPEG image.')
    if extension == '.png' and head and not head.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValidationError(f'{label} must be a valid PNG image.')
    if extension == '.webp' and head and not (head.startswith(b'RIFF') and b'WEBP' in head[:16]):
        raise ValidationError(f'{label} must be a valid WebP image.')

    uploaded_file.name = safe_name
    return uploaded_file


class BuildVestSecurityHeadersMiddleware:
    """Adds safe browser hardening headers without breaking inline app scripts."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.headers.setdefault('Permissions-Policy', 'camera=(), microphone=(), geolocation=()')
        response.headers.setdefault('Cross-Origin-Opener-Policy', 'same-origin')
        response.headers.setdefault('X-Permitted-Cross-Domain-Policies', 'none')
        if not getattr(settings, 'DEBUG', False):
            response.headers.setdefault('Cache-Control', 'no-store, max-age=0')
        return response
