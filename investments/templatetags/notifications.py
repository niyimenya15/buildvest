
from django import template

register = template.Library()


@register.simple_tag
def unread_notifications_count(user):
    if not getattr(user, 'is_authenticated', False):
        return 0
    return user.notifications.filter(is_read=False).count()
