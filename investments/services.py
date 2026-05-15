from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Max, Q, Sum
from django.utils import timezone

from .models import (
    DailyAllocation,
    EquipmentInvestment,
    Notification,
    ReferralBonus,
    ReferralInvite,
    WalletTransaction,
    WalletRecharge,
    WithdrawalRequest,
    WITHDRAWAL_MINIMUM_AMOUNT,
)

REFERRAL_PERCENTAGE = Decimal('10.00')
MILESTONE_TARGET = 50
MILESTONE_BONUS = Decimal('500000.00')
ALLOCATION_WAIT_HOURS = 24
ALLOCATION_WAIT = timedelta(hours=ALLOCATION_WAIT_HOURS)


def notify(user, title, message, level=Notification.Level.INFO):
    return Notification.objects.create(user=user, title=title, message=message, level=level)


@transaction.atomic
def approve_investment(investment, admin_user=None):
    investment = EquipmentInvestment.objects.select_for_update().select_related('equipment', 'user').get(pk=investment.pk)
    if investment.status == EquipmentInvestment.Status.ACTIVE:
        return investment
    if investment.status == EquipmentInvestment.Status.AWAITING_PAYMENT:
        raise ValueError('Payment proof has not been submitted yet.')

    equipment = investment.equipment
    if equipment.available_slots < investment.shares:
        raise ValueError('Not enough available slots for this equipment.')

    equipment.sold_slots += investment.shares
    equipment.save(update_fields=['sold_slots', 'updated_at'])

    investment.status = EquipmentInvestment.Status.ACTIVE
    investment.approved_by = admin_user
    investment.approved_at = timezone.now()
    investment.started_at = investment.started_at or timezone.now()
    investment.save()

    profile = investment.user.profile
    profile.total_invested += investment.amount
    profile.save(update_fields=['total_invested'])

    notify(
        investment.user,
        'Investment approved',
        f'Your {equipment.name} investment is now active.',
        Notification.Level.SUCCESS,
    )
    credit_referral_bonus(investment, admin_user=admin_user)
    return investment


@transaction.atomic
def reject_investment(investment, admin_user=None, note=''):
    investment = EquipmentInvestment.objects.select_for_update().get(pk=investment.pk)
    if investment.status == EquipmentInvestment.Status.ACTIVE:
        raise ValueError('Active investments cannot be rejected. Mark them completed instead.')
    investment.status = EquipmentInvestment.Status.REJECTED
    investment.admin_note = note or investment.admin_note
    investment.approved_by = admin_user
    investment.save(update_fields=['status', 'admin_note', 'approved_by', 'updated_at'])
    notify(investment.user, 'Investment rejected', 'Your investment request was not approved.', Notification.Level.WARNING)
    return investment


@transaction.atomic
def credit_referral_bonus(investment, admin_user=None):
    referred_profile = investment.user.profile
    inviter = referred_profile.referred_by
    if not inviter:
        return None

    invite, _ = ReferralInvite.objects.get_or_create(inviter=inviter, referred_user=investment.user)
    if invite.status != ReferralInvite.Status.VERIFIED:
        invite.status = ReferralInvite.Status.VERIFIED
        invite.verified_at = timezone.now()
        invite.save(update_fields=['status', 'verified_at'])

    bonus, created = ReferralBonus.objects.get_or_create(
        investment=investment,
        defaults={
            'inviter': inviter,
            'referred_user': investment.user,
            'percentage': REFERRAL_PERCENTAGE,
            'amount': (investment.amount * REFERRAL_PERCENTAGE / Decimal('100')).quantize(Decimal('0.01')),
        },
    )
    if created:
        profile = inviter.profile
        profile.wallet_balance += bonus.amount
        profile.referral_earnings += bonus.amount
        profile.save(update_fields=['wallet_balance', 'referral_earnings'])
        WalletTransaction.objects.create(
            user=inviter,
            transaction_type=WalletTransaction.TxnType.REFERRAL,
            direction=WalletTransaction.Direction.CREDIT,
            amount=bonus.amount,
            description=f'10% referral bonus from {investment.user.username}',
            created_by=admin_user,
        )
        notify(inviter, 'Referral bonus credited', f'You earned TZS {bonus.amount:,.0f} referral bonus.', Notification.Level.SUCCESS)
        check_and_credit_milestone(inviter, admin_user=admin_user)
    return bonus


@transaction.atomic
def check_and_credit_milestone(user, admin_user=None):
    profile = user.profile
    if profile.referral_milestone_paid:
        return False
    verified_count = ReferralInvite.objects.filter(inviter=user, status=ReferralInvite.Status.VERIFIED).count()
    if verified_count < MILESTONE_TARGET:
        return False

    profile.wallet_balance += MILESTONE_BONUS
    profile.milestone_bonus_total += MILESTONE_BONUS
    profile.referral_milestone_paid = True
    profile.save(update_fields=['wallet_balance', 'milestone_bonus_total', 'referral_milestone_paid'])
    WalletTransaction.objects.create(
        user=user,
        transaction_type=WalletTransaction.TxnType.MILESTONE,
        direction=WalletTransaction.Direction.CREDIT,
        amount=MILESTONE_BONUS,
        description='Referral milestone bonus for 50 verified referrals',
        created_by=admin_user,
    )
    notify(user, 'Milestone bonus unlocked', 'You earned TZS 500,000 for reaching 50 verified referrals.', Notification.Level.SUCCESS)
    return True


def active_investments_with_allocation_state():
    return EquipmentInvestment.objects.select_related('user', 'equipment').filter(
        status=EquipmentInvestment.Status.ACTIVE
    ).annotate(
        last_allocation_at=Max(
            'daily_allocations__posted_at',
            filter=Q(daily_allocations__status=DailyAllocation.Status.POSTED),
        )
    )


def investment_next_allocation_at(investment):
    last_allocation_at = getattr(investment, 'last_allocation_at', None)
    if last_allocation_at is None and investment.pk:
        last_allocation_at = DailyAllocation.objects.filter(
            investment=investment,
            status=DailyAllocation.Status.POSTED,
        ).aggregate(last=Max('posted_at'))['last']
    anchor = last_allocation_at or investment.started_at or investment.approved_at
    if not anchor:
        return None
    return anchor + ALLOCATION_WAIT


def investment_allocation_is_due(investment, reference_time=None):
    reference_time = reference_time or timezone.now()
    next_allocation_at = investment_next_allocation_at(investment)
    return bool(next_allocation_at and reference_time >= next_allocation_at)


def due_allocation_count(reference_time=None):
    reference_time = reference_time or timezone.now()
    return sum(
        1 for investment in active_investments_with_allocation_state()
        if investment_allocation_is_due(investment, reference_time=reference_time)
    )


@transaction.atomic
def post_daily_allocations(admin_user=None, allocation_date=None, notes=''):
    allocation_date = allocation_date or timezone.localdate()
    reference_time = timezone.now()
    created_allocations = []
    active_investments = active_investments_with_allocation_state().select_for_update()

    for investment in active_investments:
        if not investment_allocation_is_due(investment, reference_time=reference_time):
            continue

        exists = DailyAllocation.objects.filter(investment=investment, allocation_date=allocation_date).exists()
        if exists:
            continue

        allocation_number = investment.allocation_count + 1
        allocation = DailyAllocation.objects.create(
            investment=investment,
            user=investment.user,
            equipment=investment.equipment,
            allocation_date=allocation_date,
            allocation_number=allocation_number,
            amount=investment.daily_return_amount,
            daily_rate=investment.daily_rate,
            posted_by=admin_user,
            notes=notes,
        )
        investment.allocation_count += 1
        investment.total_earned += investment.daily_return_amount
        investment.save(update_fields=['allocation_count', 'total_earned', 'updated_at'])

        profile = investment.user.profile
        profile.wallet_balance += investment.daily_return_amount
        profile.total_earned += investment.daily_return_amount
        profile.save(update_fields=['wallet_balance', 'total_earned'])

        WalletTransaction.objects.create(
            user=investment.user,
            transaction_type=WalletTransaction.TxnType.ALLOCATION,
            direction=WalletTransaction.Direction.CREDIT,
            amount=investment.daily_return_amount,
            description=f'Daily allocation #{allocation_number} from {investment.equipment.name}',
            created_by=admin_user,
        )
        notify(
            investment.user,
            'Daily allocation posted',
            f'TZS {investment.daily_return_amount:,.0f} was added to your wallet after 24 hours.',
            Notification.Level.SUCCESS,
        )
        created_allocations.append(allocation)
    return created_allocations


@transaction.atomic
def approve_recharge(recharge, admin_user=None):
    recharge = WalletRecharge.objects.select_for_update().select_related('user').get(pk=recharge.pk)
    if recharge.status == WalletRecharge.Status.APPROVED:
        return recharge
    if recharge.status == WalletRecharge.Status.AWAITING_PAYMENT:
        raise ValueError('Recharge proof has not been submitted yet.')
    if recharge.status in [WalletRecharge.Status.REJECTED, WalletRecharge.Status.CANCELLED]:
        raise ValueError('Rejected or cancelled recharges cannot be approved.')

    profile = recharge.user.profile
    profile.wallet_balance += recharge.amount
    profile.save(update_fields=['wallet_balance'])

    recharge.status = WalletRecharge.Status.APPROVED
    recharge.approved_by = admin_user
    recharge.approved_at = timezone.now()
    recharge.save(update_fields=['status', 'approved_by', 'approved_at', 'updated_at'])

    WalletTransaction.objects.create(
        user=recharge.user,
        transaction_type=WalletTransaction.TxnType.RECHARGE,
        direction=WalletTransaction.Direction.CREDIT,
        amount=recharge.amount,
        description=f'Wallet recharge approved ({recharge.order_reference})',
        created_by=admin_user,
    )
    notify(recharge.user, 'Recharge approved', f'TZS {recharge.amount:,.0f} has been added to your wallet.', Notification.Level.SUCCESS)
    return recharge


@transaction.atomic
def reject_recharge(recharge, admin_user=None, note=''):
    recharge = WalletRecharge.objects.select_for_update().select_related('user').get(pk=recharge.pk)
    if recharge.status == WalletRecharge.Status.APPROVED:
        raise ValueError('Approved recharges cannot be rejected.')
    recharge.status = WalletRecharge.Status.REJECTED
    recharge.admin_note = note or recharge.admin_note
    recharge.approved_by = admin_user
    recharge.approved_at = timezone.now()
    recharge.save(update_fields=['status', 'admin_note', 'approved_by', 'approved_at', 'updated_at'])
    notify(recharge.user, 'Recharge rejected', 'Your wallet recharge was not approved. Please contact support if you need help.', Notification.Level.WARNING)
    return recharge


@transaction.atomic
def buy_equipment_with_wallet(user, equipment, shares, admin_user=None):
    shares = int(shares)
    if shares < equipment.min_shares:
        raise ValueError(f'Minimum shares is {equipment.min_shares}.')
    max_shares = min(equipment.max_shares, equipment.available_slots)
    if shares > max_shares:
        raise ValueError(f'Maximum available shares is {max_shares}.')

    amount = (equipment.price_per_share * Decimal(shares)).quantize(Decimal('0.01'))
    profile = user.profile
    if (profile.wallet_balance or Decimal('0.00')) < amount:
        needed = amount - (profile.wallet_balance or Decimal('0.00'))
        raise ValueError(f'Insufficient wallet balance. Recharge at least TZS {needed:,.0f} to buy these shares.')

    profile.wallet_balance -= amount
    profile.save(update_fields=['wallet_balance'])

    investment = EquipmentInvestment.objects.create(
        user=user,
        equipment=equipment,
        shares=shares,
        payment_method=EquipmentInvestment.PaymentMethod.WALLET,
        status=EquipmentInvestment.Status.PENDING,
        payment_reference='Wallet purchase',
        proof_submitted_at=timezone.now(),
    )

    WalletTransaction.objects.create(
        user=user,
        transaction_type=WalletTransaction.TxnType.INVESTMENT,
        direction=WalletTransaction.Direction.DEBIT,
        amount=amount,
        description=f'Bought {shares} share(s) in {equipment.name}',
        created_by=admin_user,
    )

    approve_investment(investment, admin_user=admin_user)
    notify(user, 'Shares purchased', f'Your {equipment.name} shares are active. TZS {amount:,.0f} was deducted from your wallet.', Notification.Level.SUCCESS)
    return investment


def user_withdrawal_unlocked(user):
    return withdrawable_amount(user) >= WITHDRAWAL_MINIMUM_AMOUNT


def allocation_unlock_status(user):
    """Return a friendly status for the minimum withdrawal rule."""
    available = withdrawable_amount(user)
    remaining = max(WITHDRAWAL_MINIMUM_AMOUNT - available, Decimal('0.00'))
    is_unlocked = remaining <= Decimal('0.00')
    if is_unlocked:
        message = f'Your wallet is eligible for withdrawal. Minimum request is TZS {WITHDRAWAL_MINIMUM_AMOUNT:,.0f}.'
    elif available > Decimal('0.00'):
        message = (
            f'Minimum withdrawal is TZS {WITHDRAWAL_MINIMUM_AMOUNT:,.0f}. '
            f'You need TZS {remaining:,.0f} more before requesting a payout.'
        )
    else:
        message = f'Minimum withdrawal is TZS {WITHDRAWAL_MINIMUM_AMOUNT:,.0f}. Earn or recharge your wallet first.'
    return {
        'has_active_investment': EquipmentInvestment.objects.filter(user=user, status=EquipmentInvestment.Status.ACTIVE).exists(),
        'current_allocations': DailyAllocation.objects.filter(user=user).count(),
        'remaining_allocations': 0,
        'remaining_amount': remaining,
        'minimum_amount': WITHDRAWAL_MINIMUM_AMOUNT,
        'is_unlocked': is_unlocked,
        'message': message,
    }

def reserved_withdrawal_amount(user):
    return WithdrawalRequest.objects.filter(
        user=user,
        status__in=[WithdrawalRequest.Status.PENDING, WithdrawalRequest.Status.APPROVED],
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')


def instant_bonus_available(user):
    """Return referral and milestone bonus credit that has not already been paid out."""
    bonus_credit = WalletTransaction.objects.filter(
        user=user,
        direction=WalletTransaction.Direction.CREDIT,
        transaction_type__in=[WalletTransaction.TxnType.REFERRAL, WalletTransaction.TxnType.MILESTONE],
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    reserved = reserved_withdrawal_amount(user)
    already_paid = user.profile.total_withdrawn or Decimal('0.00')
    available = bonus_credit - already_paid - reserved
    return max(available, Decimal('0.00'))


def withdrawable_amount(user):
    """Return wallet balance available for a new withdrawal request.

    The former five-allocation lock has been replaced with a minimum request
    amount. Pending/approved requests remain reserved to prevent duplicate
    withdrawals against the same wallet balance.
    """
    reserved = reserved_withdrawal_amount(user)
    return max((user.profile.wallet_balance or Decimal('0.00')) - reserved, Decimal('0.00'))


@transaction.atomic
def approve_withdrawal(withdrawal, admin_user=None):
    withdrawal = WithdrawalRequest.objects.select_for_update().select_related('user').get(pk=withdrawal.pk)
    if withdrawal.status != WithdrawalRequest.Status.PENDING:
        return withdrawal
    withdrawal.status = WithdrawalRequest.Status.APPROVED
    withdrawal.approved_by = admin_user
    withdrawal.approved_at = timezone.now()
    withdrawal.save(update_fields=['status', 'approved_by', 'approved_at'])
    notify(withdrawal.user, 'Withdrawal approved', 'Your withdrawal request has been approved.', Notification.Level.SUCCESS)
    return withdrawal


@transaction.atomic
def mark_withdrawal_paid(withdrawal, admin_user=None):
    withdrawal = WithdrawalRequest.objects.select_for_update().select_related('user').get(pk=withdrawal.pk)
    if withdrawal.status == WithdrawalRequest.Status.PAID:
        return withdrawal
    if withdrawal.status == WithdrawalRequest.Status.REJECTED:
        raise ValueError('Rejected withdrawals cannot be marked as paid.')

    profile = withdrawal.user.profile
    if profile.wallet_balance < withdrawal.amount:
        raise ValueError('Insufficient wallet balance for this withdrawal.')

    profile.wallet_balance -= withdrawal.amount
    profile.total_withdrawn += withdrawal.amount
    profile.save(update_fields=['wallet_balance', 'total_withdrawn'])
    withdrawal.status = WithdrawalRequest.Status.PAID
    withdrawal.approved_by = admin_user or withdrawal.approved_by
    withdrawal.approved_at = withdrawal.approved_at or timezone.now()
    withdrawal.paid_at = timezone.now()
    withdrawal.save(update_fields=['status', 'approved_by', 'approved_at', 'paid_at'])
    WalletTransaction.objects.create(
        user=withdrawal.user,
        transaction_type=WalletTransaction.TxnType.WITHDRAWAL,
        direction=WalletTransaction.Direction.DEBIT,
        amount=withdrawal.amount,
        description='Withdrawal paid',
        created_by=admin_user,
    )
    notify(withdrawal.user, 'Withdrawal paid', f'TZS {withdrawal.amount:,.0f} has been marked as paid.', Notification.Level.SUCCESS)
    return withdrawal


@transaction.atomic
def reject_withdrawal(withdrawal, admin_user=None, note=''):
    withdrawal = WithdrawalRequest.objects.select_for_update().get(pk=withdrawal.pk)
    if withdrawal.status == WithdrawalRequest.Status.PAID:
        raise ValueError('Paid withdrawals cannot be rejected.')
    withdrawal.status = WithdrawalRequest.Status.REJECTED
    withdrawal.approved_by = admin_user
    withdrawal.approved_at = timezone.now()
    withdrawal.admin_note = note or withdrawal.admin_note
    withdrawal.save(update_fields=['status', 'approved_by', 'approved_at', 'admin_note'])
    notify(withdrawal.user, 'Withdrawal rejected', 'Your withdrawal request was rejected.', Notification.Level.WARNING)
    return withdrawal


def portfolio_summary(user):
    investments = EquipmentInvestment.objects.filter(user=user)
    active = investments.filter(status=EquipmentInvestment.Status.ACTIVE)
    totals = investments.aggregate(total=Sum('amount'), earned=Sum('total_earned'))
    return {
        'total_invested': totals['total'] or Decimal('0.00'),
        'total_earned': totals['earned'] or Decimal('0.00'),
        'active_count': active.count(),
        'allocation_count': DailyAllocation.objects.filter(user=user).count(),
        'withdrawal_unlocked': user_withdrawal_unlocked(user),
    }
