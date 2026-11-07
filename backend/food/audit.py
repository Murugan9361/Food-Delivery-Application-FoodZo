from .models import AuditLog


def get_client_ip(request):
    """Extract client IP address from request."""
    if not request:
        return ''
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0].strip()
    else:
        ip = request.META.get('REMOTE_ADDR', '')
    return ip


def get_user_agent(request):
    """Extract user agent from request."""
    if not request:
        return ''
    return request.META.get('HTTP_USER_AGENT', '')[:500]


def log_admin_action(request, action, target_type, target_id, before=None, after=None, reason=""):
    """
    Log an administrative intervention or action immutably.
    """
    actor = request.user if request and request.user.is_authenticated else None
    ip = get_client_ip(request)
    ua = get_user_agent(request)

    return AuditLog.objects.create(
        actor=actor,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        before=before or {},
        after=after or {},
        reason=reason or '',
        ip=ip,
        user_agent=ua
    )
