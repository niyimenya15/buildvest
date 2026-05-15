from django.contrib import admin

from .models import (
    DailyAllocation,
    Equipment,
    EquipmentCategory,
    EquipmentInvestment,
    Notification,
    HelpArticle,
    ChatbotMessage,
    ReferralBonus,
    ReferralInvite,
    WalletTransaction,
    WalletRecharge,
    WithdrawalRequest,
    SupportConversation,
    SupportMessage,
    UserFeedback,
)


@admin.register(EquipmentCategory)
class EquipmentCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'icon')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'price_per_share', 'daily_interest_rate', 'available_slots', 'is_active', 'featured')
    list_filter = ('category', 'risk_level', 'is_active', 'featured')
    search_fields = ('name', 'description', 'location')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(EquipmentInvestment)
class EquipmentInvestmentAdmin(admin.ModelAdmin):
    list_display = ('user', 'equipment', 'shares', 'amount', 'daily_rate', 'daily_return_amount', 'payment_method', 'allocation_count', 'status', 'created_at')
    list_filter = ('status', 'payment_method', 'equipment')
    search_fields = ('user__username', 'equipment__name', 'payment_reference', 'transaction_message')
    readonly_fields = ('amount', 'daily_rate', 'daily_return_amount', 'total_earned', 'allocation_count')


@admin.register(DailyAllocation)
class DailyAllocationAdmin(admin.ModelAdmin):
    list_display = ('user', 'equipment', 'allocation_number', 'allocation_date', 'amount', 'daily_rate', 'status')
    list_filter = ('allocation_date', 'status', 'equipment')
    search_fields = ('user__username', 'equipment__name')


@admin.register(ReferralInvite)
class ReferralInviteAdmin(admin.ModelAdmin):
    list_display = ('inviter', 'referred_user', 'status', 'verified_at', 'created_at')
    list_filter = ('status',)
    search_fields = ('inviter__username', 'referred_user__username')


@admin.register(ReferralBonus)
class ReferralBonusAdmin(admin.ModelAdmin):
    list_display = ('inviter', 'referred_user', 'investment', 'percentage', 'amount', 'status', 'created_at')
    list_filter = ('status',)


@admin.register(WithdrawalRequest)
class WithdrawalRequestAdmin(admin.ModelAdmin):
    list_display = ('user', 'amount', 'method', 'account_number', 'status', 'created_at', 'paid_at')
    list_filter = ('status', 'method')
    search_fields = ('user__username', 'account_name', 'account_number')


@admin.register(WalletRecharge)
class WalletRechargeAdmin(admin.ModelAdmin):
    list_display = ('user', 'amount', 'payment_method', 'status', 'order_reference', 'created_at', 'approved_at')
    list_filter = ('status', 'payment_method', 'created_at')
    search_fields = ('user__username', 'order_reference', 'payment_reference', 'transaction_message')
    readonly_fields = ('order_reference', 'created_at', 'updated_at', 'approved_at')


@admin.register(WalletTransaction)
class WalletTransactionAdmin(admin.ModelAdmin):
    list_display = ('user', 'transaction_type', 'direction', 'amount', 'description', 'created_at')
    list_filter = ('transaction_type', 'direction')
    search_fields = ('user__username', 'description')


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'title', 'level', 'is_read', 'created_at')
    list_filter = ('level', 'is_read')
    search_fields = ('user__username', 'title', 'message')



@admin.register(HelpArticle)
class HelpArticleAdmin(admin.ModelAdmin):
    list_display = ('title', 'role', 'sort_order', 'is_active', 'updated_at')
    list_filter = ('role', 'is_active')
    search_fields = ('title', 'summary', 'content', 'keywords')
    prepopulated_fields = {'slug': ('title',)}
    ordering = ('role', 'sort_order', 'title')


@admin.register(ChatbotMessage)
class ChatbotMessageAdmin(admin.ModelAdmin):
    list_display = ('user', 'question', 'matched_article', 'created_at')
    list_filter = ('matched_article', 'created_at')
    search_fields = ('question', 'answer', 'user__username')
    readonly_fields = ('user', 'question', 'answer', 'matched_article', 'created_at')



class SupportMessageInline(admin.TabularInline):
    model = SupportMessage
    extra = 0
    readonly_fields = ('sender', 'sender_role', 'body', 'created_at')
    can_delete = False


@admin.register(SupportConversation)
class SupportConversationAdmin(admin.ModelAdmin):
    list_display = ('id', 'display_name', 'user', 'status', 'assigned_to', 'unread_for_staff', 'last_message_at')
    list_filter = ('status', 'assigned_to')
    search_fields = ('display_name', 'user__username', 'last_message')
    inlines = [SupportMessageInline]


@admin.register(SupportMessage)
class SupportMessageAdmin(admin.ModelAdmin):
    list_display = ('conversation', 'sender_role', 'sender', 'short_body', 'created_at')
    list_filter = ('sender_role', 'created_at')
    search_fields = ('body', 'sender__username', 'conversation__display_name')

    def short_body(self, obj):
        return obj.body[:70]


@admin.register(UserFeedback)
class UserFeedbackAdmin(admin.ModelAdmin):
    list_display = ('display_name', 'phone', 'status', 'is_featured', 'created_at')
    list_filter = ('status', 'is_featured', 'created_at')
    search_fields = ('display_name', 'phone', 'message')
    readonly_fields = ('created_at', 'updated_at', 'reviewed_at')
