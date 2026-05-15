from decimal import Decimal
import random
import string

from django.conf import settings
from django.db import models


class Profile(models.Model):
    class PayoutNetwork(models.TextChoices):
        MPESA = 'mpesa', 'M-Pesa'
        YAS_TIGO = 'yas_tigo_pesa', 'Mix by Yas / Tigo Pesa'
        AIRTEL = 'airtel_money', 'Airtel Money'
        HALOPESA = 'halopesa', 'HaloPesa'

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile')
    phone = models.CharField(max_length=30, blank=True)
    city = models.CharField(max_length=80, blank=True)
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)

    # Default payout details. The user can still change these details on every withdrawal request.
    payout_network = models.CharField(max_length=30, choices=PayoutNetwork.choices, blank=True)
    payout_phone = models.CharField(max_length=30, blank=True)
    payout_account_name = models.CharField(max_length=120, blank=True)

    referral_code = models.CharField(max_length=12, unique=True, db_index=True, blank=True)
    referred_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='referred_profiles',
    )
    wallet_balance = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    total_invested = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    total_earned = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    referral_earnings = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    milestone_bonus_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    total_withdrawn = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    referral_milestone_paid = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.username} profile'

    @staticmethod
    def make_referral_code():
        prefix = 'BV'
        for _ in range(100):
            code = prefix + ''.join(random.choices(string.digits, k=6))
            if not Profile.objects.filter(referral_code=code).exists():
                return code
        return prefix + ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))

    def save(self, *args, **kwargs):
        if not self.referral_code:
            self.referral_code = self.make_referral_code()
        super().save(*args, **kwargs)

    @property
    def verified_referrals_count(self):
        from investments.models import ReferralInvite
        return ReferralInvite.objects.filter(inviter=self.user, status=ReferralInvite.Status.VERIFIED).count()

    @property
    def milestone_progress_percent(self):
        count = min(self.verified_referrals_count, 50)
        return int((count / 50) * 100)

    @property
    def has_payout_details(self):
        return bool(self.payout_network and self.payout_phone and self.payout_account_name)
