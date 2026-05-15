from django.db.models import Q
from django.utils import timezone

from .models import HelpArticle, SupportConversation, SupportMessage


def visible_help_articles_for_user(user):
    # Public help center and chatbot should guide investors only.
    # Admin operational instructions are kept out of the public/customer UI.
    roles = [HelpArticle.Role.PUBLIC, HelpArticle.Role.INVESTOR]
    return HelpArticle.objects.filter(is_active=True, role__in=roles).order_by('role', 'sort_order', 'title')


def suggested_help_articles(user, limit=5):
    return list(visible_help_articles_for_user(user).values('title', 'summary', 'role')[:limit])


def find_chatbot_answer(user, question):
    cleaned = (question or '').strip()[:500]
    if not cleaned:
        return (
            'Ask me about BuildVest, how to invest, manual payments, pending payments, withdrawals, or referral rewards.',
            None,
        )

    normalized = cleaned.lower()
    # Swahili aliases help chatbot shortcuts/questions find the same dynamic help articles.
    alias_map = {
        'malipo': 'payment pay recharge wallet tigo airtel',
        'kulipa': 'payment pay recharge wallet',
        'lipa': 'payment pay recharge wallet',
        'muamala': 'payment proof receipt transaction',
        'risiti': 'payment proof receipt',
        'recharge': 'recharge wallet top up',
        'ongeza': 'recharge wallet top up',
        'salio': 'wallet balance recharge',
        'kutoa': 'withdraw withdrawal payout',
        'toa': 'withdraw withdrawal payout',
        'pesa': 'payment wallet withdraw payout',
        'hisa': 'investment shares invest equipment',
        'kuwekeza': 'investment invest shares equipment',
        'wekeza': 'investment invest shares equipment',
        'faida': 'daily allocation earnings return profit',
        'riba': 'daily allocation earnings return profit',
        'referral': 'referral invite bonus',
        'alika': 'referral invite bonus',
        'msaada': 'help customer care support',
    }
    expanded_terms = []
    for key, value in alias_map.items():
        if key in normalized:
            expanded_terms.append(value)
    if expanded_terms:
        normalized = normalized + ' ' + ' '.join(expanded_terms)
    words = [
        word.strip('.,?!:;()[]{}"\'')
        for word in normalized.split()
        if len(word.strip('.,?!:;()[]{}"\'')) >= 3
    ]
    articles = list(visible_help_articles_for_user(user))
    best_article = None
    best_score = 0

    for article in articles:
        haystack = ' '.join([
            article.title,
            article.summary,
            article.content,
            article.keywords,
        ]).lower()
        score = 0
        for keyword in article.keyword_list():
            if keyword and keyword in normalized:
                score += 5
        for word in words:
            if word in haystack:
                score += 1
        if score > best_score:
            best_score = score
            best_article = article

    if best_article and best_score > 0:
        return best_article.content, best_article

    # Live support mode: do not auto-insert acknowledgement messages.
    # If no help article matches, the investor's message should wait for
    # a real staff/admin response.
    return '', None


def support_display_name(user):
    if getattr(user, 'is_authenticated', False):
        name = user.get_full_name() or user.username
        return name.strip() or user.username
    return 'Guest investor'


def ensure_session_key(session):
    if session is None:
        return ''
    if not session.session_key:
        session.create()
    return session.session_key or ''


def get_or_create_support_conversation(user, session=None):
    if getattr(user, 'is_authenticated', False):
        conversation = (
            SupportConversation.objects
            .filter(user=user, status=SupportConversation.Status.OPEN)
            .order_by('-last_message_at', '-created_at')
            .first()
        )
        if conversation:
            return conversation
        return SupportConversation.objects.create(
            user=user,
            display_name=support_display_name(user),
            status=SupportConversation.Status.OPEN,
        )

    session_key = ensure_session_key(session)
    conversation = None
    if session_key:
        conversation = (
            SupportConversation.objects
            .filter(session_key=session_key, status=SupportConversation.Status.OPEN)
            .order_by('-last_message_at', '-created_at')
            .first()
        )
    if conversation:
        return conversation
    return SupportConversation.objects.create(
        session_key=session_key,
        display_name='Guest investor',
        status=SupportConversation.Status.OPEN,
    )


def create_support_message(conversation, *, sender=None, role=SupportMessage.SenderRole.USER, body='', mark_staff_unread=True):
    clean_body = (body or '').strip()[:1200]
    message = SupportMessage.objects.create(
        conversation=conversation,
        sender=sender if getattr(sender, 'is_authenticated', False) else None,
        sender_role=role,
        body=clean_body,
    )
    conversation.last_message = clean_body[:220]
    conversation.last_message_at = timezone.now()
    if role == SupportMessage.SenderRole.USER and mark_staff_unread:
        conversation.unread_for_staff += 1
    elif role == SupportMessage.SenderRole.STAFF:
        conversation.unread_for_user += 1
        if sender and getattr(sender, 'is_staff', False) and not conversation.assigned_to:
            conversation.assigned_to = sender
    conversation.save(update_fields=['last_message', 'last_message_at', 'unread_for_staff', 'unread_for_user', 'assigned_to', 'updated_at'])
    return message


def serialize_support_message(message):
    sender = message.sender
    sender_name = 'BuildVest Care'
    if message.sender_role == SupportMessage.SenderRole.USER:
        sender_name = support_display_name(sender) if sender else (message.conversation.display_name or 'Investor')
    elif message.sender_role == SupportMessage.SenderRole.STAFF:
        sender_name = support_display_name(sender) if sender else 'BuildVest Staff'
    elif message.sender_role == SupportMessage.SenderRole.SYSTEM:
        sender_name = 'System'

    return {
        'id': message.id,
        'conversation_id': message.conversation_id,
        'role': message.sender_role,
        'body': message.body,
        'sender_name': sender_name,
        'created_at': message.created_at.strftime('%Y-%m-%d %H:%M'),
    }


def recent_support_messages(conversation, limit=40):
    # Live support should display real conversation messages only.
    # Older automated bot/system acknowledgements are intentionally hidden
    # so the chat stays clean for both investors and staff.
    qs = (
        conversation.messages
        .select_related('sender')
        .filter(sender_role__in=[SupportMessage.SenderRole.USER, SupportMessage.SenderRole.STAFF])
        .order_by('-created_at')[:limit]
    )
    return [serialize_support_message(item) for item in reversed(list(qs))]
