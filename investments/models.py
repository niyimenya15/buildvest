from decimal import Decimal

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify




WITHDRAWAL_MINIMUM_AMOUNT = Decimal('20000.00')

PAYMENT_AGENT_DETAILS = {
    'mpesa': {
        'label': 'M-Pesa',
        'phone': '0790439494',
        'name': 'Rose Robeto Chaula',
        'logo': 'M-Pesa',
    },
    'yas_tigo_pesa': {
        'label': 'Mix by Yas / Tigo Pesa',
        'phone': '0714464882',
        'name': 'Paskali Simon Mkalanga',
        'logo': 'YAS',
    },
    'airtel_money': {
        'label': 'Airtel Money',
        'phone': '0666287157',
        'name': 'Sabrina Abdallah Nzige',
        'logo': 'airtel',
    },
}


def generate_payment_reference():
    stamp = timezone.now().strftime('%y%m%d%H%M%S')
    return f'BV-{stamp}-{timezone.now().microsecond:06d}'


class EquipmentCategory(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.CharField(max_length=220, blank=True)
    icon = models.CharField(max_length=30, blank=True, default='🏗️')

    class Meta:
        verbose_name_plural = 'Equipment categories'
        ordering = ['name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Equipment(models.Model):
    class RiskLevel(models.TextChoices):
        LOW = 'low', 'Low'
        MEDIUM = 'medium', 'Medium'
        HIGH = 'high', 'High'

    name = models.CharField(max_length=180)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    category = models.ForeignKey(EquipmentCategory, on_delete=models.SET_NULL, null=True, related_name='equipment')
    image = models.ImageField(upload_to='equipment/', blank=True, null=True)
    description = models.CharField(max_length=260, blank=True)
    location = models.CharField(max_length=120, default='Dar es Salaam')
    price_per_share = models.DecimalField(max_digits=14, decimal_places=2)
    daily_interest_rate = models.DecimalField(max_digits=5, decimal_places=2, help_text='Daily rate percentage, e.g. 8 or 10')
    total_slots = models.PositiveIntegerField(default=100)
    sold_slots = models.PositiveIntegerField(default=0)
    min_shares = models.PositiveIntegerField(default=1)
    max_shares = models.PositiveIntegerField(default=10)
    risk_level = models.CharField(max_length=20, choices=RiskLevel.choices, default=RiskLevel.LOW)
    is_active = models.BooleanField(default=True)
    featured = models.BooleanField(default=False)
    badge = models.CharField(max_length=60, blank=True, default='Daily returns')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['price_per_share', 'name']

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or 'equipment'
            slug = base
            counter = 2
            while Equipment.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('investments:equipment_detail', kwargs={'slug': self.slug})

    @property
    def available_slots(self):
        return max(self.total_slots - self.sold_slots, 0)

    @property
    def daily_return_per_share(self):
        return (self.price_per_share * self.daily_interest_rate / Decimal('100')).quantize(Decimal('0.01'))

    @property
    def five_day_return_per_share(self):
        return (self.daily_return_per_share * Decimal('5')).quantize(Decimal('0.01'))


class EquipmentInvestment(models.Model):
    class Status(models.TextChoices):
        AWAITING_PAYMENT = 'awaiting_payment', 'Awaiting Payment'
        PENDING = 'pending', 'Under Review'
        ACTIVE = 'active', 'Active'
        COMPLETED = 'completed', 'Completed'
        REJECTED = 'rejected', 'Rejected'
        CANCELLED = 'cancelled', 'Cancelled'

    class PaymentMethod(models.TextChoices):
        MPESA = 'mpesa', 'M-Pesa'
        YAS_TIGO = 'yas_tigo_pesa', 'Mix by Yas / Tigo Pesa'
        AIRTEL = 'airtel_money', 'Airtel Money'
        WALLET = 'wallet', 'Wallet Balance'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='equipment_investments')
    equipment = models.ForeignKey(Equipment, on_delete=models.PROTECT, related_name='investments')
    shares = models.PositiveIntegerField(default=1)
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    daily_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    daily_return_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    total_earned = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    allocation_count = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.AWAITING_PAYMENT)
    payment_method = models.CharField(max_length=30, choices=PaymentMethod.choices, blank=True)
    order_reference = models.CharField(max_length=40, unique=True, db_index=True, blank=True, null=True)
    payment_started_at = models.DateTimeField(null=True, blank=True)
    proof_submitted_at = models.DateTimeField(null=True, blank=True)
    payment_reference = models.CharField(max_length=120, blank=True)
    transaction_message = models.TextField(blank=True)
    payment_proof = models.FileField(upload_to='payment_proofs/', blank=True, null=True)
    admin_note = models.TextField(blank=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_investments')
    approved_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user} - {self.equipment} ({self.shares} shares)'

    def calculate_amounts(self):
        self.amount = (self.equipment.price_per_share * Decimal(self.shares)).quantize(Decimal('0.01'))
        self.daily_rate = self.equipment.daily_interest_rate
        self.daily_return_amount = (self.amount * self.daily_rate / Decimal('100')).quantize(Decimal('0.01'))

    def save(self, *args, **kwargs):
        if self.equipment_id:
            self.calculate_amounts()
        if not self.order_reference:
            reference = generate_payment_reference()
            while EquipmentInvestment.objects.filter(order_reference=reference).exclude(pk=self.pk).exists():
                reference = generate_payment_reference()
            self.order_reference = reference
        super().save(*args, **kwargs)

    @property
    def payment_agent(self):
        return PAYMENT_AGENT_DETAILS.get(self.payment_method, {})

    @property
    def payment_agent_label(self):
        return self.payment_agent.get('label', self.get_payment_method_display() if self.payment_method else '')

    @property
    def payment_agent_phone(self):
        return self.payment_agent.get('phone', '')

    @property
    def payment_agent_name(self):
        return self.payment_agent.get('name', '')

    @property
    def can_upload_payment_proof(self):
        return self.status == self.Status.AWAITING_PAYMENT

    @property
    def can_request_withdrawal(self):
        if self.status != self.Status.ACTIVE:
            return False
        try:
            balance = self.user.profile.wallet_balance or Decimal('0.00')
        except Exception:
            balance = Decimal('0.00')
        return balance >= WITHDRAWAL_MINIMUM_AMOUNT


class DailyAllocation(models.Model):
    class Status(models.TextChoices):
        POSTED = 'posted', 'Posted'
        REVERSED = 'reversed', 'Reversed'

    investment = models.ForeignKey(EquipmentInvestment, on_delete=models.CASCADE, related_name='daily_allocations')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='daily_allocations')
    equipment = models.ForeignKey(Equipment, on_delete=models.PROTECT, related_name='daily_allocations')
    allocation_date = models.DateField(default=timezone.localdate)
    allocation_number = models.PositiveIntegerField()
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    daily_rate = models.DecimalField(max_digits=5, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.POSTED)
    posted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='posted_allocations')
    notes = models.CharField(max_length=220, blank=True)
    posted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-allocation_date', '-posted_at']
        constraints = [
            models.UniqueConstraint(fields=['investment', 'allocation_date'], name='unique_daily_allocation_per_investment_date'),
            models.UniqueConstraint(fields=['investment', 'allocation_number'], name='unique_daily_allocation_number_per_investment'),
        ]

    def __str__(self):
        return f'{self.investment} allocation {self.allocation_number}'


class ReferralInvite(models.Model):
    class Status(models.TextChoices):
        JOINED = 'joined', 'Joined'
        VERIFIED = 'verified', 'Verified'
        REJECTED = 'rejected', 'Rejected'

    inviter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_referrals')
    referred_user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='referral_invite')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.JOINED)
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.inviter} invited {self.referred_user}'


class ReferralBonus(models.Model):
    class Status(models.TextChoices):
        CREDITED = 'credited', 'Credited'
        REVERSED = 'reversed', 'Reversed'

    inviter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='referral_bonuses')
    referred_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='earned_referral_bonuses')
    investment = models.OneToOneField(EquipmentInvestment, on_delete=models.CASCADE, related_name='referral_bonus')
    percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('10.00'))
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.CREDITED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.inviter} bonus {self.amount}'


class WithdrawalRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        APPROVED = 'approved', 'Approved'
        PAID = 'paid', 'Paid'
        REJECTED = 'rejected', 'Rejected'

    class Method(models.TextChoices):
        MPESA = 'mpesa', 'M-Pesa'
        YAS_TIGO = 'yas_tigo_pesa', 'Mix by Yas / Tigo Pesa'
        AIRTEL = 'airtel_money', 'Airtel Money'
        WALLET = 'wallet', 'Wallet Balance'
        HALOPESA = 'halopesa', 'HaloPesa'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='withdrawals')
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    method = models.CharField(max_length=30, choices=Method.choices, default=Method.MPESA)
    account_name = models.CharField(max_length=120, help_text='Registered mobile money account name')
    account_number = models.CharField(max_length=30, help_text='Phone number that should receive this withdrawal')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    admin_note = models.TextField(blank=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_withdrawals')
    approved_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user} withdrawal {self.amount}'


class WalletRecharge(models.Model):
    class Status(models.TextChoices):
        AWAITING_PAYMENT = 'awaiting_payment', 'Awaiting Payment'
        PENDING = 'pending', 'Under Review'
        APPROVED = 'approved', 'Approved'
        REJECTED = 'rejected', 'Rejected'
        CANCELLED = 'cancelled', 'Cancelled'

    class PaymentMethod(models.TextChoices):
        MPESA = 'mpesa', 'M-Pesa'
        YAS_TIGO = 'yas_tigo_pesa', 'Mix by Yas / Tigo Pesa'
        AIRTEL = 'airtel_money', 'Airtel Money'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='wallet_recharges')
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    payment_method = models.CharField(max_length=30, choices=PaymentMethod.choices)
    order_reference = models.CharField(max_length=40, unique=True, db_index=True, blank=True, null=True)
    payment_started_at = models.DateTimeField(null=True, blank=True)
    proof_submitted_at = models.DateTimeField(null=True, blank=True)
    payment_reference = models.CharField(max_length=120, blank=True)
    transaction_message = models.TextField(blank=True)
    payment_proof = models.FileField(upload_to='recharge_proofs/', blank=True, null=True)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.AWAITING_PAYMENT)
    admin_note = models.TextField(blank=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_recharges')
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user} recharge {self.amount}'

    def save(self, *args, **kwargs):
        if not self.order_reference:
            reference = generate_payment_reference().replace('BV-', 'BVR-')
            while WalletRecharge.objects.filter(order_reference=reference).exclude(pk=self.pk).exists():
                reference = generate_payment_reference().replace('BV-', 'BVR-')
            self.order_reference = reference
        super().save(*args, **kwargs)

    @property
    def payment_agent(self):
        return PAYMENT_AGENT_DETAILS.get(self.payment_method, {})

    @property
    def payment_agent_label(self):
        return self.payment_agent.get('label', self.get_payment_method_display())

    @property
    def payment_agent_phone(self):
        return self.payment_agent.get('phone', '')

    @property
    def payment_agent_name(self):
        return self.payment_agent.get('name', '')

    @property
    def can_upload_payment_proof(self):
        return self.status == self.Status.AWAITING_PAYMENT


class WalletTransaction(models.Model):
    class TxnType(models.TextChoices):
        ALLOCATION = 'allocation', 'Daily Allocation'
        REFERRAL = 'referral', 'Referral Bonus'
        MILESTONE = 'milestone', 'Milestone Bonus'
        WITHDRAWAL = 'withdrawal', 'Withdrawal'
        RECHARGE = 'recharge', 'Wallet Recharge'
        INVESTMENT = 'investment', 'Investment Purchase'
        ADJUSTMENT = 'adjustment', 'Adjustment'

    class Direction(models.TextChoices):
        CREDIT = 'credit', 'Credit'
        DEBIT = 'debit', 'Debit'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='wallet_transactions')
    transaction_type = models.CharField(max_length=20, choices=TxnType.choices)
    direction = models.CharField(max_length=10, choices=Direction.choices)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    description = models.CharField(max_length=220)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_wallet_transactions')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user} {self.direction} {self.amount}'


class Notification(models.Model):
    class Level(models.TextChoices):
        INFO = 'info', 'Info'
        SUCCESS = 'success', 'Success'
        WARNING = 'warning', 'Warning'
        DANGER = 'danger', 'Danger'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=140)
    message = models.CharField(max_length=260)
    level = models.CharField(max_length=20, choices=Level.choices, default=Level.INFO)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title

class HelpArticle(models.Model):
    class Role(models.TextChoices):
        PUBLIC = 'public', 'Public / Guest'
        INVESTOR = 'investor', 'Investor'
        ADMIN = 'admin', 'Admin / Staff'

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.PUBLIC)
    title = models.CharField(max_length=160)
    slug = models.SlugField(max_length=190, unique=True, blank=True)
    summary = models.CharField(max_length=260, blank=True)
    content = models.TextField(help_text='Customer-care answer or role instruction shown inside the app.')
    keywords = models.CharField(max_length=260, blank=True, help_text='Comma-separated words the chatbot should match.')
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['role', 'sort_order', 'title']

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title) or 'help-article'
            slug = base
            counter = 2
            while HelpArticle.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    def keyword_list(self):
        return [item.strip().lower() for item in self.keywords.split(',') if item.strip()]


class ChatbotMessage(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='chatbot_messages')
    question = models.CharField(max_length=500)
    answer = models.TextField()
    matched_article = models.ForeignKey(HelpArticle, on_delete=models.SET_NULL, null=True, blank=True, related_name='chatbot_messages')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.question[:80]


class UserFeedback(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending Review'
        APPROVED = 'approved', 'Approved'
        REJECTED = 'rejected', 'Rejected'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='feedbacks')
    display_name = models.CharField(max_length=140)
    phone = models.CharField(max_length=30, blank=True)
    message = models.TextField(max_length=800)
    reference_image = models.ImageField(upload_to='feedback_references/', blank=True, null=True, help_text='Optional screenshot/reference image from BuildVest payment or payout experience.')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    is_featured = models.BooleanField(default=False)
    admin_note = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_feedbacks')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-is_featured', '-created_at']

    def __str__(self):
        return f'{self.display_name} feedback'

    @property
    def short_message(self):
        if len(self.message) <= 140:
            return self.message
        return self.message[:137] + '...'



class SupportConversation(models.Model):
    class Status(models.TextChoices):
        OPEN = 'open', 'Open'
        CLOSED = 'closed', 'Closed'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='support_conversations')
    session_key = models.CharField(max_length=80, blank=True, db_index=True)
    display_name = models.CharField(max_length=140, blank=True, default='Investor')
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_support_conversations')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    last_message = models.CharField(max_length=240, blank=True)
    last_message_at = models.DateTimeField(default=timezone.now)
    unread_for_staff = models.PositiveIntegerField(default=0)
    unread_for_user = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-last_message_at', '-created_at']

    def __str__(self):
        return f'Support #{self.pk} - {self.display_name or self.user or self.session_key}'


class SupportMessage(models.Model):
    class SenderRole(models.TextChoices):
        USER = 'user', 'Investor'
        STAFF = 'staff', 'Staff'
        BOT = 'bot', 'Bot'
        SYSTEM = 'system', 'System'

    conversation = models.ForeignKey(SupportConversation, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='support_messages')
    sender_role = models.CharField(max_length=20, choices=SenderRole.choices, default=SenderRole.USER)
    body = models.TextField(max_length=1200)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'{self.sender_role}: {self.body[:70]}'
