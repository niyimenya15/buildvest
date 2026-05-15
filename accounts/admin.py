from django.contrib import admin

from .models import Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = (
        'user', 'phone', 'payout_network', 'payout_phone', 'payout_account_name',
        'wallet_balance', 'referral_code', 'created_at',
    )
    search_fields = ('user__username', 'user__email', 'phone', 'payout_phone', 'payout_account_name', 'referral_code')
    list_filter = ('payout_network', 'referral_milestone_paid', 'created_at')
    readonly_fields = ('referral_code', 'created_at')
