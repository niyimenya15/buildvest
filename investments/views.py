import json
from decimal import Decimal

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from buildvest.security import rate_limit_response

from .forms import EquipmentForm, EquipmentInvestmentForm, PaymentProofForm, StartPaymentForm, UserFeedbackForm, WithdrawalRequestForm, WalletPurchaseForm, WalletRechargeForm, WalletRechargeProofForm
from .models import (
    DailyAllocation,
    Equipment,
    EquipmentCategory,
    EquipmentInvestment,
    HelpArticle,
    ChatbotMessage,
    ReferralBonus,
    ReferralInvite,
    Notification,
    WalletTransaction,
    WalletRecharge,
    WithdrawalRequest,
    WITHDRAWAL_MINIMUM_AMOUNT,
    SupportConversation,
    SupportMessage,
    UserFeedback,
)
from .support import (
    create_support_message,
    find_chatbot_answer,
    get_or_create_support_conversation,
    recent_support_messages,
    suggested_help_articles,
    visible_help_articles_for_user,
)
from .services import (
    allocation_unlock_status,
    approve_investment,
    approve_recharge,
    approve_withdrawal,
    buy_equipment_with_wallet,
    due_allocation_count,
    mark_withdrawal_paid,
    portfolio_summary,
    post_daily_allocations,
    reject_investment,
    reject_recharge,
    reject_withdrawal,
    instant_bonus_available,
    user_withdrawal_unlocked,
    withdrawable_amount,
)


def money(value):
    value = value or Decimal('0.00')
    return value.quantize(Decimal('0.01'))


PAYMENT_METHODS = {
    EquipmentInvestment.PaymentMethod.MPESA: {
        'code': EquipmentInvestment.PaymentMethod.MPESA,
        'label': 'M-Pesa',
        'phone': '0790439494',
        'name': 'Rose Robeto Chaula',
        'logo': 'M-Pesa',
        'theme': 'mpesa',
        'swahili_message': (
            'Lipa kupitia M-Pesa kwenda namba 0790439494, jina Rose Robeto Chaula. '
            'Baada ya kutuma pesa, rudi kwenye system uendelee na order yako, '
            'kisha upload picha ya muamala au copy message ya muamala kwa ajili ya uthibitisho.'
        ),
    },
    EquipmentInvestment.PaymentMethod.YAS_TIGO: {
        'code': EquipmentInvestment.PaymentMethod.YAS_TIGO,
        'label': 'Mix by Yas / Tigo Pesa',
        'phone': '0714464882',
        'name': 'Paskali Simon Mkalanga',
        'logo': 'YAS',
        'theme': 'yas',
        'swahili_message': (
            'Lipa kupitia Mix by Yas / Tigo Pesa kwenda namba 0714464882, '
            'jina Paskali Simon Mkalanga. Baada ya kutuma pesa, rudi kwenye system '
            'ufungue Pending Payment yako, kisha upload picha ya muamala au copy message ya muamala kwa ajili ya uthibitisho.'
        ),
    },
    EquipmentInvestment.PaymentMethod.AIRTEL: {
        'code': EquipmentInvestment.PaymentMethod.AIRTEL,
        'label': 'Airtel Money',
        'phone': '0666287157',
        'name': 'Sabrina Abdallah Nzige',
        'logo': 'airtel',
        'theme': 'airtel',
        'swahili_message': (
            'Lipa kupitia Airtel Money kwenda namba 0666287157, jina Sabrina Abdallah Nzige. '
            'Baada ya kutuma pesa, rudi kwenye system uendelee na Pending Payment yako, '
            'kisha upload picha ya muamala au copy message ya muamala kwa ajili ya uthibitisho.'
        ),
    },
}

def equipment_estimate_payload(equipment, shares):
    try:
        shares = int(shares)
    except (TypeError, ValueError):
        shares = equipment.min_shares
    max_shares = min(equipment.max_shares, equipment.available_slots)
    shares = max(equipment.min_shares, min(shares, max_shares))
    amount = (equipment.price_per_share * Decimal(shares)).quantize(Decimal('0.01'))
    daily = (amount * equipment.daily_interest_rate / Decimal('100')).quantize(Decimal('0.01'))
    weekly = (daily * Decimal('7')).quantize(Decimal('0.01'))
    monthly = (daily * Decimal('30')).quantize(Decimal('0.01'))
    five_allocations = (daily * Decimal('5')).quantize(Decimal('0.01'))
    return {
        'shares': shares,
        'amount': amount,
        'daily': daily,
        'weekly': weekly,
        'monthly': monthly,
        'five_day': five_allocations,
        'rate': equipment.daily_interest_rate,
        'min_shares': equipment.min_shares,
        'max_shares': max_shares,
    }


def format_currency(value):
    return f'TZS {Decimal(value):,.0f}'


def notify_staff_payment_submission(investment):
    staff_users = User.objects.filter(is_staff=True, is_active=True)
    for staff_user in staff_users:
        Notification.objects.create(
            user=staff_user,
            title='Payment proof submitted',
            message=f'{investment.user.username} submitted payment proof for {investment.equipment.name}.',
            level=Notification.Level.INFO,
        )


def home(request):
    if request.user.is_authenticated:
        if request.user.is_staff:
            return redirect('investments:staff_dashboard')
        return redirect('investments:dashboard')
    featured_equipment = Equipment.objects.filter(is_active=True, featured=True).select_related('category')[:6]
    if not featured_equipment:
        featured_equipment = Equipment.objects.filter(is_active=True).select_related('category')[:6]
    feedbacks = UserFeedback.objects.filter(status=UserFeedback.Status.APPROVED).order_by('-is_featured', '-created_at')[:8]
    stats = {
        'equipment_count': Equipment.objects.filter(is_active=True).count(),
        'active_investments': EquipmentInvestment.objects.filter(status=EquipmentInvestment.Status.ACTIVE).count(),
        'daily_rate_start': '8%',
    }
    return render(request, 'investments/home.html', {
        'featured_equipment': featured_equipment,
        'feedbacks': feedbacks,
        'stats': stats,
    })


def equipment_list(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect('investments:staff_equipment')
    equipment = Equipment.objects.filter(is_active=True).select_related('category')
    categories = EquipmentCategory.objects.all()
    query = request.GET.get('q', '').strip()
    category_slug = request.GET.get('category', '').strip()
    tier = (request.GET.get('tier') or request.GET.get('price') or 'all').strip().lower()

    if query:
        equipment = equipment.filter(Q(name__icontains=query) | Q(description__icontains=query) | Q(location__icontains=query))
    if category_slug:
        equipment = equipment.filter(category__slug=category_slug)

    # App-style filter tabs mirror the public home screen.
    tier_filters = {
        'starter': Q(price_per_share__lte=Decimal('80000')),
        'popular': Q(price_per_share__gte=Decimal('100000'), price_per_share__lte=Decimal('150000')),
        'vip': Q(price_per_share__gte=Decimal('150001'), price_per_share__lte=Decimal('200000')),
        'high': Q(price_per_share__gte=Decimal('200001')),
    }
    selected_tier = {'low': 'starter', 'mid': 'popular', 'high': 'high'}.get(tier, tier if tier in tier_filters else 'all')
    if selected_tier in tier_filters:
        equipment = equipment.filter(tier_filters[selected_tier])

    paginator = Paginator(equipment, 9)
    page = paginator.get_page(request.GET.get('page'))
    return render(request, 'investments/equipment_list.html', {
        'page': page,
        'categories': categories,
        'selected_tier': selected_tier,
        'query': query,
        'category_slug': category_slug,
    })


def equipment_detail(request, slug):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect('investments:staff_equipment')
    equipment = get_object_or_404(Equipment.objects.select_related('category'), slug=slug, is_active=True)
    pending_order = None
    if request.user.is_authenticated:
        pending_order = EquipmentInvestment.objects.filter(
            user=request.user,
            equipment=equipment,
            status=EquipmentInvestment.Status.AWAITING_PAYMENT,
        ).select_related('equipment').first()

    form = WalletPurchaseForm(equipment=equipment)
    estimate = equipment_estimate_payload(equipment, request.GET.get('shares') or equipment.min_shares)
    wallet_balance = request.user.profile.wallet_balance if request.user.is_authenticated else Decimal('0.00')
    return render(request, 'investments/equipment_detail.html', {
        'equipment': equipment,
        'form': form,
        'estimate': estimate,
        'payment_methods': PAYMENT_METHODS,
        'pending_order': pending_order,
        'wallet_balance': wallet_balance,
        'recharge_url': reverse('investments:wallet_recharge'),
    })

def api_equipment_estimate(request, slug):
    equipment = get_object_or_404(Equipment.objects.select_related('category'), slug=slug, is_active=True)
    estimate = equipment_estimate_payload(equipment, request.GET.get('shares') or equipment.min_shares)
    return JsonResponse({
        'ok': True,
        'estimate': {
            'shares': estimate['shares'],
            'amount': str(estimate['amount']),
            'daily': str(estimate['daily']),
            'weekly': str(estimate['weekly']),
            'monthly': str(estimate['monthly']),
            'five_day': str(estimate['five_day']),
            'rate': str(estimate['rate']),
            'min_shares': estimate['min_shares'],
            'max_shares': estimate['max_shares'],
            'amount_display': format_currency(estimate['amount']),
            'daily_display': format_currency(estimate['daily']),
            'weekly_display': format_currency(estimate['weekly']),
            'monthly_display': format_currency(estimate['monthly']),
            'five_day_display': format_currency(estimate['five_day']),
        },
    })


def api_payment_methods(request, slug):
    get_object_or_404(Equipment, slug=slug, is_active=True)
    return JsonResponse({
        'ok': True,
        'methods': PAYMENT_METHODS,
    })


@require_POST
def api_start_payment(request, slug):
    limited = rate_limit_response(request, 'start-payment', limit=20, window=600)
    if limited:
        return limited

    if not request.user.is_authenticated:
        return JsonResponse({
            'ok': False,
            'auth_required': True,
            'message': 'Please login or create an account to continue with payment.',
            'login_url': reverse('accounts:login') + '?next=' + request.META.get('HTTP_REFERER', reverse('investments:equipment_list')),
            'register_url': reverse('accounts:register') + '?next=' + request.META.get('HTTP_REFERER', reverse('investments:equipment_list')),
        }, status=401)

    if request.user.is_staff:
        return JsonResponse({
            'ok': False,
            'message': 'Admin accounts cannot create investor payment orders.',
        }, status=403)

    equipment = get_object_or_404(Equipment.objects.select_related('category'), slug=slug, is_active=True)
    form = StartPaymentForm(request.POST, equipment=equipment)
    if not form.is_valid():
        return JsonResponse({
            'ok': False,
            'message': 'Please select valid shares and payment method.',
            'errors': form.errors,
        }, status=400)

    shares = form.cleaned_data['shares']
    payment_method = form.cleaned_data['payment_method']

    investment = EquipmentInvestment.objects.filter(
        user=request.user,
        equipment=equipment,
        status=EquipmentInvestment.Status.AWAITING_PAYMENT,
    ).first()
    created = False
    if investment is None:
        investment = EquipmentInvestment(
            user=request.user,
            equipment=equipment,
            status=EquipmentInvestment.Status.AWAITING_PAYMENT,
        )
        created = True

    investment.shares = shares
    investment.payment_method = payment_method
    investment.payment_started_at = timezone.now()
    investment.save()

    if created:
        Notification.objects.create(
            user=request.user,
            title='Payment order created',
            message=f'Your payment order for {equipment.name} has been saved. You can resume it anytime from your dashboard.',
            level=Notification.Level.INFO,
        )

    return JsonResponse({
        'ok': True,
        'message': 'Payment order created. You can leave and come back anytime to upload proof.',
        'order_reference': investment.order_reference,
        'resume_url': reverse('investments:payment_order_detail', kwargs={'reference': investment.order_reference}),
        'amount_display': format_currency(investment.amount),
        'payment_method': investment.payment_method,
        'payment_method_display': investment.get_payment_method_display(),
        'agent_phone': investment.payment_agent_phone,
        'agent_name': investment.payment_agent_name,
    })


@login_required
def payment_order_detail(request, reference):
    investment = get_object_or_404(
        EquipmentInvestment.objects.select_related('equipment', 'user'),
        order_reference=reference,
        user=request.user,
    )

    if investment.status != EquipmentInvestment.Status.AWAITING_PAYMENT:
        messages.info(request, 'This payment order has already been submitted or processed.')
        return redirect('investments:dashboard')

    if request.method == 'POST':
        limited = rate_limit_response(request, 'payment-proof-page', limit=10, window=900)
        if limited:
            return limited
        form = PaymentProofForm(request.POST, request.FILES, instance=investment)
        if form.is_valid():
            order = form.save(commit=False)
            order.status = EquipmentInvestment.Status.PENDING
            order.proof_submitted_at = timezone.now()
            order.save()
            Notification.objects.create(
                user=request.user,
                title='Payment proof received',
                message='Your payment proof has been received and is pending admin verification.',
                level=Notification.Level.SUCCESS,
            )
            notify_staff_payment_submission(order)
            messages.success(request, 'Payment proof submitted. Your investment is pending verification.')
            return redirect('investments:dashboard')
    else:
        form = PaymentProofForm(instance=investment)

    method = PAYMENT_METHODS.get(investment.payment_method, {})
    return render(request, 'investments/payment_order_detail.html', {
        'investment': investment,
        'equipment': investment.equipment,
        'form': form,
        'method': method,
    })


@login_required
@require_POST
def api_submit_payment_proof(request, reference):
    limited = rate_limit_response(request, 'payment-proof-api', limit=10, window=900)
    if limited:
        return limited

    investment = get_object_or_404(
        EquipmentInvestment.objects.select_related('equipment'),
        order_reference=reference,
        user=request.user,
        status=EquipmentInvestment.Status.AWAITING_PAYMENT,
    )
    form = PaymentProofForm(request.POST, request.FILES, instance=investment)
    if not form.is_valid():
        return JsonResponse({
            'ok': False,
            'message': 'Upload a receipt screenshot or paste the transaction message.',
            'errors': form.errors,
        }, status=400)

    order = form.save(commit=False)
    order.status = EquipmentInvestment.Status.PENDING
    order.proof_submitted_at = timezone.now()
    order.save()
    Notification.objects.create(
        user=request.user,
        title='Payment proof received',
        message='Your payment proof has been received and is pending admin verification.',
        level=Notification.Level.SUCCESS,
    )
    notify_staff_payment_submission(order)
    return JsonResponse({
        'ok': True,
        'message': 'Payment proof submitted. Your investment is pending verification.',
        'redirect_url': reverse('investments:dashboard'),
        'investment_id': order.id,
    })


def notify_staff_recharge_submission(recharge):
    staff_users = User.objects.filter(is_staff=True, is_active=True)
    for staff_user in staff_users:
        Notification.objects.create(
            user=staff_user,
            title='Recharge proof submitted',
            message=f'{recharge.user.username} submitted recharge proof for {format_currency(recharge.amount)}.',
            level=Notification.Level.INFO,
        )


@login_required
@require_POST
def api_buy_with_wallet(request, slug):
    limited = rate_limit_response(request, 'wallet-buy', limit=30, window=600)
    if limited:
        return limited

    if request.user.is_staff:
        return JsonResponse({'ok': False, 'message': 'Admin accounts cannot buy investor shares.'}, status=403)
    equipment = get_object_or_404(Equipment.objects.select_related('category'), slug=slug, is_active=True)
    form = WalletPurchaseForm(request.POST, equipment=equipment)
    if not form.is_valid():
        return JsonResponse({'ok': False, 'message': 'Please select valid shares.', 'errors': form.errors}, status=400)
    estimate = equipment_estimate_payload(equipment, form.cleaned_data['shares'])
    amount = estimate['amount']
    wallet_balance = request.user.profile.wallet_balance or Decimal('0.00')
    if wallet_balance < amount:
        needed = amount - wallet_balance
        return JsonResponse({
            'ok': False,
            'insufficient_balance': True,
            'message': f'Insufficient wallet balance. Recharge at least {format_currency(needed)} to buy these shares.',
            'wallet_balance_display': format_currency(wallet_balance),
            'amount_display': format_currency(amount),
            'needed_display': format_currency(needed),
            'recharge_url': reverse('investments:wallet_recharge') + f'?amount={int(needed)}',
        }, status=402)
    try:
        investment = buy_equipment_with_wallet(request.user, equipment, form.cleaned_data['shares'])
    except ValueError as exc:
        return JsonResponse({'ok': False, 'message': str(exc)}, status=400)
    return JsonResponse({
        'ok': True,
        'message': 'Shares purchased successfully from your wallet.',
        'redirect_url': reverse('investments:dashboard'),
        'investment_id': investment.id,
        'wallet_balance_display': format_currency(request.user.profile.wallet_balance),
    })


@login_required
def wallet_recharge(request):
    if request.user.is_staff:
        return redirect('investments:staff_dashboard')
    pending_recharges = WalletRecharge.objects.filter(
        user=request.user,
        status__in=[WalletRecharge.Status.AWAITING_PAYMENT, WalletRecharge.Status.PENDING],
    )[:5]
    initial_amount = request.GET.get('amount') or ''
    if request.method == 'POST':
        limited = rate_limit_response(request, 'wallet-recharge', limit=10, window=900)
        if limited:
            return limited
        form = WalletRechargeForm(request.POST)
        if form.is_valid():
            recharge = form.save(commit=False)
            recharge.user = request.user
            recharge.status = WalletRecharge.Status.AWAITING_PAYMENT
            recharge.payment_started_at = timezone.now()
            recharge.save()
            Notification.objects.create(
                user=request.user,
                title='Recharge order created',
                message=f'Your wallet recharge order for {format_currency(recharge.amount)} has been saved.',
                level=Notification.Level.INFO,
            )
            return redirect('investments:wallet_recharge_detail', reference=recharge.order_reference)
    else:
        form = WalletRechargeForm(initial={'amount': initial_amount})
    return render(request, 'investments/wallet_recharge.html', {
        'form': form,
        'payment_methods': PAYMENT_METHODS,
        'pending_recharges': pending_recharges,
    })


@login_required
def wallet_recharge_detail(request, reference):
    if request.user.is_staff:
        return redirect('investments:staff_dashboard')
    recharge = get_object_or_404(WalletRecharge.objects.select_related('user'), order_reference=reference, user=request.user)
    if recharge.status != WalletRecharge.Status.AWAITING_PAYMENT:
        messages.info(request, 'This recharge has already been submitted or processed.')
        return redirect('investments:withdrawals')
    if request.method == 'POST':
        limited = rate_limit_response(request, 'recharge-proof-page', limit=10, window=900)
        if limited:
            return limited
        form = WalletRechargeProofForm(request.POST, request.FILES, instance=recharge)
        if form.is_valid():
            order = form.save(commit=False)
            order.status = WalletRecharge.Status.PENDING
            order.proof_submitted_at = timezone.now()
            order.save()
            Notification.objects.create(
                user=request.user,
                title='Recharge proof received',
                message='Your wallet recharge proof has been received and is pending admin verification.',
                level=Notification.Level.SUCCESS,
            )
            notify_staff_recharge_submission(order)
            messages.success(request, 'Recharge proof submitted. Admin will verify it soon.')
            return redirect('investments:withdrawals')
    else:
        form = WalletRechargeProofForm(instance=recharge)
    method = PAYMENT_METHODS.get(recharge.payment_method, {})
    return render(request, 'investments/wallet_recharge_detail.html', {
        'recharge': recharge,
        'form': form,
        'method': method,
    })


@login_required
@require_POST
def api_submit_recharge_proof(request, reference):
    limited = rate_limit_response(request, 'recharge-proof-api', limit=10, window=900)
    if limited:
        return limited

    recharge = get_object_or_404(
        WalletRecharge.objects.select_related('user'),
        order_reference=reference,
        user=request.user,
        status=WalletRecharge.Status.AWAITING_PAYMENT,
    )
    form = WalletRechargeProofForm(request.POST, request.FILES, instance=recharge)
    if not form.is_valid():
        return JsonResponse({'ok': False, 'message': 'Upload a receipt screenshot or paste the transaction message.', 'errors': form.errors}, status=400)
    order = form.save(commit=False)
    order.status = WalletRecharge.Status.PENDING
    order.proof_submitted_at = timezone.now()
    order.save()
    Notification.objects.create(
        user=request.user,
        title='Recharge proof received',
        message='Your wallet recharge proof has been received and is pending admin verification.',
        level=Notification.Level.SUCCESS,
    )
    notify_staff_recharge_submission(order)
    return JsonResponse({'ok': True, 'message': 'Recharge proof submitted.', 'redirect_url': reverse('investments:withdrawals')})


@login_required
@require_POST
def api_submit_investment(request, slug):
    limited = rate_limit_response(request, 'investment-submit', limit=12, window=900)
    if limited:
        return limited

    equipment = get_object_or_404(Equipment.objects.select_related('category'), slug=slug, is_active=True)
    form = EquipmentInvestmentForm(request.POST, request.FILES, equipment=equipment)
    if not form.is_valid():
        return JsonResponse({
            'ok': False,
            'message': 'Please check the payment details and try again.',
            'errors': form.errors,
        }, status=400)

    investment = form.save(commit=False)
    investment.user = request.user
    investment.equipment = equipment
    investment.status = EquipmentInvestment.Status.PENDING
    investment.proof_submitted_at = timezone.now()
    investment.save()
    Notification.objects.create(
        user=request.user,
        title='Payment received',
        message='Your payment proof has been received and is pending admin verification.',
        level=Notification.Level.SUCCESS,
    )
    notify_staff_payment_submission(investment)
    return JsonResponse({
        'ok': True,
        'message': 'Payment received. Your investment is pending verification.',
        'redirect_url': reverse('investments:dashboard'),
        'investment_id': investment.id,
    })


@login_required
def dashboard(request):
    if request.user.is_staff:
        return redirect('investments:staff_dashboard')
    summary = portfolio_summary(request.user)
    pending_payments = EquipmentInvestment.objects.filter(
        user=request.user,
        status=EquipmentInvestment.Status.AWAITING_PAYMENT,
    ).select_related('equipment')[:5]
    investments = EquipmentInvestment.objects.filter(user=request.user).exclude(
        status=EquipmentInvestment.Status.AWAITING_PAYMENT,
    ).select_related('equipment')[:8]
    allocations = DailyAllocation.objects.filter(user=request.user).select_related('equipment')[:8]
    withdrawals = WithdrawalRequest.objects.filter(user=request.user)[:5]
    transactions = WalletTransaction.objects.filter(user=request.user)[:8]
    pending_recharges = WalletRecharge.objects.filter(user=request.user, status__in=[WalletRecharge.Status.AWAITING_PAYMENT, WalletRecharge.Status.PENDING])[:5]
    return render(request, 'investments/dashboard.html', {
        'summary': summary,
        'pending_payments': pending_payments,
        'investments': investments,
        'allocations': allocations,
        'withdrawals': withdrawals,
        'transactions': transactions,
        'pending_recharges': pending_recharges,
    })


@login_required
def portfolio(request):
    if request.user.is_staff:
        return redirect('investments:staff_investments')
    investments = EquipmentInvestment.objects.filter(user=request.user).select_related('equipment')
    return render(request, 'investments/portfolio.html', {'investments': investments})


@login_required
def referrals(request):
    if request.user.is_staff:
        return redirect('investments:staff_dashboard')
    profile = request.user.profile
    referral_link = request.build_absolute_uri(reverse('accounts:register')) + f'?ref={profile.referral_code}'
    invites = ReferralInvite.objects.filter(inviter=request.user).select_related('referred_user')[:20]
    bonuses = ReferralBonus.objects.filter(inviter=request.user).select_related('referred_user', 'investment')[:20]
    return render(request, 'investments/referrals.html', {
        'profile': profile,
        'referral_link': referral_link,
        'invites': invites,
        'bonuses': bonuses,
    })


@login_required
def withdrawals(request):
    if request.user.is_staff:
        return redirect('investments:staff_withdrawals')
    withdrawals_list = WithdrawalRequest.objects.filter(user=request.user)
    recharges = WalletRecharge.objects.filter(user=request.user)[:10]
    transactions = WalletTransaction.objects.filter(user=request.user)[:12]
    return render(request, 'investments/withdrawals.html', {
        'withdrawals': withdrawals_list,
        'unlocked': user_withdrawal_unlocked(request.user),
        'withdrawable': withdrawable_amount(request.user),
        'instant_bonus_available': instant_bonus_available(request.user),
        'minimum_withdrawal': WITHDRAWAL_MINIMUM_AMOUNT,
        'recharges': recharges,
        'transactions': transactions,
    })


@login_required
def request_withdrawal(request):
    if request.user.is_staff:
        return redirect('investments:staff_withdrawals')
    unlocked = user_withdrawal_unlocked(request.user)
    available_now = withdrawable_amount(request.user)
    if available_now < WITHDRAWAL_MINIMUM_AMOUNT:
        unlock_status = allocation_unlock_status(request.user)
        messages.warning(request, unlock_status['message'])
        return redirect('investments:withdrawals')

    if request.method == 'POST':
        limited = rate_limit_response(request, 'withdrawal-request', limit=8, window=900)
        if limited:
            return limited
        form = WithdrawalRequestForm(request.POST, user=request.user)
        if form.is_valid():
            withdrawal = form.save(commit=False)
            withdrawal.user = request.user
            withdrawal.status = WithdrawalRequest.Status.PENDING
            withdrawal.save()
            Notification.objects.create(
                user=request.user,
                title='Withdrawal request submitted',
                message=f'Your withdrawal request of {format_currency(withdrawal.amount)} is pending admin processing.',
                level=Notification.Level.INFO,
            )
            for staff_user in User.objects.filter(is_staff=True, is_active=True):
                Notification.objects.create(
                    user=staff_user,
                    title='New withdrawal request',
                    message=f'{request.user.username} requested {format_currency(withdrawal.amount)} via {withdrawal.get_method_display()}.',
                    level=Notification.Level.WARNING,
                )
            messages.success(request, 'Withdrawal request submitted. Admin will process it.')
            return redirect('investments:withdrawals')
    else:
        form = WithdrawalRequestForm(user=request.user)
    return render(request, 'investments/request_withdrawal.html', {
        'form': form,
        'withdrawable': available_now,
        'unlocked': unlocked,
        'instant_bonus_available': instant_bonus_available(request.user),
        'minimum_withdrawal': WITHDRAWAL_MINIMUM_AMOUNT,
    })


def feedbacks(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect('investments:staff_feedbacks')

    approved_feedbacks = UserFeedback.objects.filter(
        status=UserFeedback.Status.APPROVED
    ).select_related('user').order_by('-is_featured', '-created_at')[:40]

    if request.method == 'POST':
        form = UserFeedbackForm(request.POST, request.FILES)
        if form.is_valid():
            feedback = form.save(commit=False)
            if request.user.is_authenticated:
                feedback.user = request.user
                if not feedback.display_name:
                    feedback.display_name = request.user.get_full_name() or request.user.username
            feedback.status = UserFeedback.Status.PENDING
            feedback.save()
            message = 'Thank you! Your feedback has been received and will appear after review.'
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'ok': True, 'message': message})
            messages.success(request, message)
            return redirect('investments:feedbacks')
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'ok': False, 'message': 'Please check the feedback form.', 'errors': form.errors}, status=400)
    else:
        initial = {}
        if request.user.is_authenticated:
            initial['display_name'] = request.user.get_full_name() or request.user.username
            initial['phone'] = request.user.username
        form = UserFeedbackForm(initial=initial)

    return render(request, 'investments/feedbacks.html', {
        'form': form,
        'feedbacks': approved_feedbacks,
        'whatsapp_url': 'https://wa.me/255714464882?text=Hello%20BuildVest%20Care%2C%20I%20need%20help',
    })


def api_feedbacks(request):
    approved = UserFeedback.objects.filter(status=UserFeedback.Status.APPROVED).order_by('-is_featured', '-created_at')[:20]
    results = []
    for item in approved:
        image_url = ''
        if item.reference_image:
            try:
                image_url = request.build_absolute_uri(item.reference_image.url)
            except ValueError:
                image_url = ''
        results.append({
            'name': item.display_name,
            'message': item.short_message,
            'image_url': image_url,
            'created_at': item.created_at.strftime('%b %d, %Y'),
        })
    return JsonResponse({'ok': True, 'count': len(results), 'results': results})


@staff_member_required
def staff_feedbacks(request):
    status = request.GET.get('status', '')
    feedback_qs = UserFeedback.objects.select_related('user', 'reviewed_by').all()
    if status:
        feedback_qs = feedback_qs.filter(status=status)
    return render(request, 'investments/staff/feedbacks.html', {
        'feedbacks': feedback_qs,
        'status': status,
    })


@staff_member_required
@require_POST
def staff_approve_feedback(request, pk):
    feedback = get_object_or_404(UserFeedback, pk=pk)
    feedback.status = UserFeedback.Status.APPROVED
    feedback.is_featured = request.POST.get('is_featured') == 'on'
    feedback.reviewed_by = request.user
    feedback.reviewed_at = timezone.now()
    feedback.save(update_fields=['status', 'is_featured', 'reviewed_by', 'reviewed_at', 'updated_at'])
    messages.success(request, 'Feedback approved.')
    return redirect('investments:staff_feedbacks')


@staff_member_required
@require_POST
def staff_reject_feedback(request, pk):
    feedback = get_object_or_404(UserFeedback, pk=pk)
    feedback.status = UserFeedback.Status.REJECTED
    feedback.reviewed_by = request.user
    feedback.reviewed_at = timezone.now()
    feedback.admin_note = request.POST.get('admin_note', '')
    feedback.save(update_fields=['status', 'reviewed_by', 'reviewed_at', 'admin_note', 'updated_at'])
    messages.success(request, 'Feedback rejected.')
    return redirect('investments:staff_feedbacks')


@staff_member_required
def staff_dashboard(request):
    totals = {
        'users': User.objects.count(),
        'equipment': Equipment.objects.count(),
        'pending_investments': EquipmentInvestment.objects.filter(status=EquipmentInvestment.Status.PENDING).count(),
        'awaiting_payments': EquipmentInvestment.objects.filter(status=EquipmentInvestment.Status.AWAITING_PAYMENT).count(),
        'active_investments': EquipmentInvestment.objects.filter(status=EquipmentInvestment.Status.ACTIVE).count(),
        'pending_withdrawals': WithdrawalRequest.objects.filter(status=WithdrawalRequest.Status.PENDING).count(),
        'pending_recharges': WalletRecharge.objects.filter(status=WalletRecharge.Status.PENDING).count(),
        'wallet_total': money(User.objects.aggregate(total=Sum('profile__wallet_balance'))['total']),
        'open_support': SupportConversation.objects.filter(status=SupportConversation.Status.OPEN).count(),
        'unread_support': SupportConversation.objects.filter(unread_for_staff__gt=0).count(),
    }
    pending_investments = EquipmentInvestment.objects.filter(status=EquipmentInvestment.Status.PENDING).select_related('user', 'equipment')[:8]
    pending_withdrawals = WithdrawalRequest.objects.filter(status=WithdrawalRequest.Status.PENDING).select_related('user')[:8]
    pending_recharges = WalletRecharge.objects.filter(status=WalletRecharge.Status.PENDING).select_related('user')[:8]
    recent_allocations = DailyAllocation.objects.select_related('user', 'equipment')[:8]
    return render(request, 'investments/staff/dashboard.html', {
        'totals': totals,
        'pending_investments': pending_investments,
        'pending_withdrawals': pending_withdrawals,
        'pending_recharges': pending_recharges,
        'recent_allocations': recent_allocations,
    })


@staff_member_required
def staff_equipment(request):
    equipment = Equipment.objects.select_related('category').all()
    return render(request, 'investments/staff/equipment_list.html', {'equipment': equipment})


@staff_member_required
def staff_equipment_create(request):
    if request.method == 'POST':
        form = EquipmentForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, 'Equipment created successfully.')
            return redirect('investments:staff_equipment')
    else:
        form = EquipmentForm()
    return render(request, 'investments/staff/equipment_form.html', {'form': form, 'title': 'Add Equipment'})


@staff_member_required
def staff_equipment_edit(request, pk):
    equipment = get_object_or_404(Equipment, pk=pk)
    if request.method == 'POST':
        form = EquipmentForm(request.POST, request.FILES, instance=equipment)
        if form.is_valid():
            form.save()
            messages.success(request, 'Equipment updated successfully.')
            return redirect('investments:staff_equipment')
    else:
        form = EquipmentForm(instance=equipment)
    return render(request, 'investments/staff/equipment_form.html', {'form': form, 'title': 'Edit Equipment'})


@staff_member_required
def staff_recharges(request):
    status = request.GET.get('status', '')
    recharges = WalletRecharge.objects.select_related('user', 'approved_by').all()
    if status:
        recharges = recharges.filter(status=status)
    return render(request, 'investments/staff/recharges.html', {
        'recharges': recharges,
        'status': status,
    })


@staff_member_required
@require_POST
def staff_approve_recharge(request, pk):
    recharge = get_object_or_404(WalletRecharge, pk=pk)
    try:
        approve_recharge(recharge, admin_user=request.user)
        messages.success(request, 'Recharge approved and wallet credited.')
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect('investments:staff_recharges')


@staff_member_required
@require_POST
def staff_reject_recharge(request, pk):
    recharge = get_object_or_404(WalletRecharge, pk=pk)
    try:
        reject_recharge(recharge, admin_user=request.user, note=request.POST.get('note', ''))
        messages.success(request, 'Recharge rejected.')
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect('investments:staff_recharges')


@staff_member_required
def staff_investments(request):
    status = request.GET.get('status', '')
    investments = EquipmentInvestment.objects.select_related('user', 'equipment').all()
    if status:
        investments = investments.filter(status=status)
    return render(request, 'investments/staff/investments.html', {'investments': investments, 'status': status})


@staff_member_required
@require_POST
def staff_approve_investment(request, pk):
    investment = get_object_or_404(EquipmentInvestment, pk=pk)
    try:
        approve_investment(investment, admin_user=request.user)
        messages.success(request, 'Investment approved and activated.')
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect('investments:staff_investments')


@staff_member_required
@require_POST
def staff_reject_investment(request, pk):
    investment = get_object_or_404(EquipmentInvestment, pk=pk)
    try:
        reject_investment(investment, admin_user=request.user, note=request.POST.get('note', ''))
        messages.success(request, 'Investment rejected.')
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect('investments:staff_investments')


@staff_member_required
def staff_allocations(request):
    if request.method == 'POST':
        date_value = request.POST.get('allocation_date')
        allocation_date = None
        if date_value:
            try:
                allocation_date = timezone.datetime.strptime(date_value, '%Y-%m-%d').date()
            except ValueError:
                messages.error(request, 'Invalid allocation date.')
                return redirect('investments:staff_allocations')
            if allocation_date > timezone.localdate():
                messages.error(request, 'Allocation date cannot be in the future.')
                return redirect('investments:staff_allocations')
        created = post_daily_allocations(admin_user=request.user, allocation_date=allocation_date, notes=request.POST.get('notes', ''))
        if created:
            messages.success(request, f'{len(created)} eligible 24-hour daily allocations posted.')
        else:
            messages.info(request, 'No eligible investments found. First return is posted after 24 hours, then once every 24 hours.')
        return redirect('investments:staff_allocations')

    today_count = DailyAllocation.objects.filter(allocation_date=timezone.localdate()).count()
    active_count = EquipmentInvestment.objects.filter(status=EquipmentInvestment.Status.ACTIVE).count()
    eligible_count = due_allocation_count()
    allocations = DailyAllocation.objects.select_related('user', 'equipment', 'investment')[:30]
    return render(request, 'investments/staff/allocations.html', {
        'today_count': today_count,
        'active_count': active_count,
        'eligible_count': eligible_count,
        'minimum_withdrawal': WITHDRAWAL_MINIMUM_AMOUNT,
        'allocations': allocations,
    })


@staff_member_required
def staff_withdrawals(request):
    status = request.GET.get('status', '')
    withdrawals_qs = WithdrawalRequest.objects.select_related('user').all()
    if status:
        withdrawals_qs = withdrawals_qs.filter(status=status)
    return render(request, 'investments/staff/withdrawals.html', {'withdrawals': withdrawals_qs, 'status': status})


@staff_member_required
@require_POST
def staff_approve_withdrawal(request, pk):
    withdrawal = get_object_or_404(WithdrawalRequest, pk=pk)
    approve_withdrawal(withdrawal, admin_user=request.user)
    messages.success(request, 'Withdrawal approved.')
    return redirect('investments:staff_withdrawals')


@staff_member_required
@require_POST
def staff_pay_withdrawal(request, pk):
    withdrawal = get_object_or_404(WithdrawalRequest, pk=pk)
    try:
        mark_withdrawal_paid(withdrawal, admin_user=request.user)
        messages.success(request, 'Withdrawal marked as paid and wallet debited.')
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect('investments:staff_withdrawals')


@staff_member_required
@require_POST
def staff_reject_withdrawal(request, pk):
    withdrawal = get_object_or_404(WithdrawalRequest, pk=pk)
    try:
        reject_withdrawal(withdrawal, admin_user=request.user, note=request.POST.get('note', ''))
        messages.success(request, 'Withdrawal rejected.')
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect('investments:staff_withdrawals')


@login_required
def notifications_center(request):
    notifications = Notification.objects.filter(user=request.user)[:80]
    return render(request, 'investments/notifications.html', {'notifications': notifications})


@login_required
@require_POST
def notifications_mark_read(request):
    updated = Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({'ok': True, 'updated': updated, 'unread_count': 0})
    messages.success(request, 'Notifications marked as read.')
    return redirect('investments:notifications')


@login_required
@require_POST
def notifications_clear(request):
    deleted, _ = Notification.objects.filter(user=request.user).delete()
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({'ok': True, 'deleted': deleted, 'unread_count': 0})
    messages.success(request, 'Notifications cleared.')
    return redirect('investments:notifications')


@login_required
@require_POST
def notification_delete(request, pk):
    deleted, _ = Notification.objects.filter(user=request.user, pk=pk).delete()
    unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({'ok': True, 'deleted': deleted, 'unread_count': unread_count})
    if deleted:
        messages.success(request, 'Notification deleted.')
    return redirect('investments:notifications')


def help_center(request):
    articles = list(_visible_help_articles_for_user(request.user))
    grouped = {
        'public': [item for item in articles if item.role == HelpArticle.Role.PUBLIC],
        'investor': [item for item in articles if item.role == HelpArticle.Role.INVESTOR],
        'admin': [item for item in articles if item.role == HelpArticle.Role.ADMIN],
    }
    return render(request, 'investments/help_center.html', {'grouped': grouped})


def api_help_topics(request):
    articles = _visible_help_articles_for_user(request.user)
    return JsonResponse({
        'ok': True,
        'results': [
            {
                'title': item.title,
                'summary': item.summary,
                'role': item.role,
                'content': item.content,
            }
            for item in articles
        ],
    })


@require_POST
def api_chatbot(request):
    limited = rate_limit_response(request, 'chatbot', limit=45, window=300)
    if limited:
        return limited

    if request.content_type and 'application/json' in request.content_type:
        try:
            payload = json.loads(request.body.decode('utf-8') or '{}')
        except json.JSONDecodeError:
            payload = {}
    else:
        payload = request.POST

    question = (payload.get('message') or payload.get('question') or '').strip()
    mode = (payload.get('mode') or '').strip().lower()

    answer, matched_article = _chatbot_answer(request.user, question)

    # FAQ mode is used by quick customer-care chips. It should answer
    # automatically from dynamic Help Articles and should not open a live
    # support conversation unless no article matches.
    if mode in {'faq', 'help', 'auto'} and answer:
        ChatbotMessage.objects.create(
            user=request.user if request.user.is_authenticated else None,
            question=question or 'Empty question',
            answer=answer,
            matched_article=matched_article,
        )
        return JsonResponse({
            'ok': True,
            'answered': True,
            'answer': answer,
            'matched_title': matched_article.title if matched_article else '',
            'suggestions': _suggested_help_articles(request.user, limit=4),
        })

    conversation = get_or_create_support_conversation(request.user, request.session)

    if question:
        message = create_support_message(
            conversation,
            sender=request.user,
            role=SupportMessage.SenderRole.USER,
            body=question,
        )
    else:
        message = None

    # Keep a lightweight log for analytics. In live support mode, only real
    # investor/staff messages are inserted into the conversation history.
    ChatbotMessage.objects.create(
        user=request.user if request.user.is_authenticated else None,
        question=question or 'Empty question',
        answer=answer if answer else '',
        matched_article=matched_article if answer else None,
    )

    return JsonResponse({
        'ok': True,
        'answered': False,
        'answer': '',
        'conversation_id': conversation.id,
        'message_id': message.id if message else None,
        'messages': recent_support_messages(conversation),
        'suggestions': _suggested_help_articles(request.user, limit=4),
    })


@staff_member_required
def staff_support(request, conversation_id=None):
    conversations = SupportConversation.objects.select_related('user', 'assigned_to').prefetch_related('messages').order_by('-last_message_at')[:80]
    selected = None
    if conversation_id:
        selected = get_object_or_404(SupportConversation.objects.select_related('user', 'assigned_to'), pk=conversation_id)
        SupportConversation.objects.filter(pk=selected.pk).update(unread_for_staff=0)
    elif conversations:
        selected = conversations[0]
        SupportConversation.objects.filter(pk=selected.pk).update(unread_for_staff=0)

    initial_messages = recent_support_messages(selected) if selected else []
    return render(request, 'investments/staff/support.html', {
        'conversations': conversations,
        'selected': selected,
        'initial_messages': initial_messages,
    })


@staff_member_required
@require_POST
def staff_close_support(request, conversation_id):
    conversation = get_object_or_404(SupportConversation, pk=conversation_id)
    conversation.status = SupportConversation.Status.CLOSED
    conversation.assigned_to = request.user
    conversation.save(update_fields=['status', 'assigned_to', 'updated_at'])
    create_support_message(
        conversation,
        sender=request.user,
        role=SupportMessage.SenderRole.SYSTEM,
        body='This support conversation was closed by staff.',
        mark_staff_unread=False,
    )
    messages.success(request, 'Support conversation closed.')
    return redirect('investments:staff_support')


def api_docs(request):
    return render(request, 'investments/api_docs.html')


def api_overview(request):
    return JsonResponse({
        'name': 'BuildVest API',
        'version': '1.0',
        'endpoints': {
            'equipment': request.build_absolute_uri(reverse('investments:api_equipment')),
            'equipment_estimate': request.build_absolute_uri('/api/v1/equipment/<slug>/estimate/?shares=1'),
            'payment_methods': request.build_absolute_uri('/api/v1/equipment/<slug>/payment-methods/'),
            'start_payment': request.build_absolute_uri('/api/v1/equipment/<slug>/start-payment/'),
            'buy_with_wallet': request.build_absolute_uri('/api/v1/equipment/<slug>/buy-with-wallet/'),
            'submit_recharge_proof': request.build_absolute_uri('/api/v1/recharges/<reference>/submit-proof/'),
            'submit_payment_proof': request.build_absolute_uri('/api/v1/payments/<reference>/submit-proof/'),
            'submit_investment': request.build_absolute_uri('/api/v1/equipment/<slug>/submit-investment/'),
            'dashboard': request.build_absolute_uri(reverse('investments:api_dashboard')),
            'portfolio': request.build_absolute_uri(reverse('investments:api_portfolio')),
            'notifications': request.build_absolute_uri(reverse('investments:api_notifications')),
            'help_topics': request.build_absolute_uri(reverse('investments:api_help_topics')),
            'chatbot': request.build_absolute_uri(reverse('investments:api_chatbot')),
            'feedback': request.build_absolute_uri(reverse('investments:api_feedbacks')),
        },
    })


def _absolute_media_url(request, field):
    if not field:
        return ''
    try:
        return request.build_absolute_uri(field.url)
    except ValueError:
        return ''


def api_equipment(request):
    equipment_qs = Equipment.objects.filter(is_active=True).select_related('category')
    data = []
    for item in equipment_qs:
        data.append({
            'id': item.id,
            'name': item.name,
            'slug': item.slug,
            'category': item.category.name if item.category else '',
            'description': item.description,
            'location': item.location,
            'price_per_share': str(item.price_per_share),
            'daily_interest_rate': str(item.daily_interest_rate),
            'daily_return_per_share': str(item.daily_return_per_share),
            'five_day_return_per_share': str(item.five_day_return_per_share),
            'available_slots': item.available_slots,
            'total_slots': item.total_slots,
            'risk_level': item.risk_level,
            'image_url': _absolute_media_url(request, item.image),
            'detail_url': request.build_absolute_uri(item.get_absolute_url()),
        })
    return JsonResponse({'count': len(data), 'results': data})


@login_required
def api_dashboard(request):
    summary = portfolio_summary(request.user)
    return JsonResponse({
        'user': {
            'id': request.user.id,
            'username': request.user.username,
            'referral_code': request.user.profile.referral_code,
        },
        'wallet': {
            'balance': str(request.user.profile.wallet_balance),
            'total_invested': str(request.user.profile.total_invested),
            'total_earned': str(request.user.profile.total_earned),
            'referral_earnings': str(request.user.profile.referral_earnings),
            'total_withdrawn': str(request.user.profile.total_withdrawn),
            'default_payout': {
                'network': request.user.profile.payout_network,
                'network_display': request.user.profile.get_payout_network_display() if request.user.profile.payout_network else '',
                'phone': request.user.profile.payout_phone,
                'account_name': request.user.profile.payout_account_name,
            },
        },
        'summary': {
            'active_investments': summary['active_count'],
            'allocation_count': summary['allocation_count'],
            'withdrawal_unlocked': summary['withdrawal_unlocked'],
            'pending_payments': EquipmentInvestment.objects.filter(user=request.user, status=EquipmentInvestment.Status.AWAITING_PAYMENT).count(),
            'pending_recharges': WalletRecharge.objects.filter(user=request.user, status__in=[WalletRecharge.Status.AWAITING_PAYMENT, WalletRecharge.Status.PENDING]).count(),
            'withdrawable_amount': str(withdrawable_amount(request.user)),
            'instant_bonus_available': str(instant_bonus_available(request.user)),
        },
        'unread_notifications': Notification.objects.filter(user=request.user, is_read=False).count(),
    })


@login_required
def api_portfolio(request):
    investments = EquipmentInvestment.objects.filter(user=request.user).select_related('equipment')
    results = []
    for investment in investments:
        results.append({
            'id': investment.id,
            'equipment': investment.equipment.name,
            'equipment_slug': investment.equipment.slug,
            'shares': investment.shares,
            'amount': str(investment.amount),
            'daily_rate': str(investment.daily_rate),
            'daily_return_amount': str(investment.daily_return_amount),
            'allocation_count': investment.allocation_count,
            'total_earned': str(investment.total_earned),
            'status': investment.status,
            'order_reference': investment.order_reference or '',
            'resume_url': request.build_absolute_uri(reverse('investments:payment_order_detail', kwargs={'reference': investment.order_reference})) if investment.order_reference and investment.status == EquipmentInvestment.Status.AWAITING_PAYMENT else '',
            'can_request_withdrawal': investment.can_request_withdrawal,
            'created_at': investment.created_at.isoformat(),
        })
    return JsonResponse({'count': len(results), 'results': results})


@login_required
def api_notifications(request):
    notifications = Notification.objects.filter(user=request.user)[:20]
    return JsonResponse({
        'unread_count': Notification.objects.filter(user=request.user, is_read=False).count(),
        'notifications': [
            {
                'id': item.id,
                'title': item.title,
                'message': item.message,
                'level': item.level,
                'is_read': item.is_read,
                'created_at': item.created_at.strftime('%b %d, %Y %H:%M'),
                'delete_url': reverse('investments:api_delete_notification', kwargs={'pk': item.id}),
            }
            for item in notifications
        ],
        'clear_url': reverse('investments:api_clear_notifications'),
    })


@login_required
@require_POST
def api_mark_notifications_read(request):
    updated = Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return JsonResponse({'ok': True, 'updated': updated, 'unread_count': 0})


@login_required
@require_POST
def api_clear_notifications(request):
    deleted, _ = Notification.objects.filter(user=request.user).delete()
    return JsonResponse({'ok': True, 'deleted': deleted, 'unread_count': 0, 'notifications': []})


@login_required
@require_POST
def api_delete_notification(request, pk):
    deleted, _ = Notification.objects.filter(user=request.user, pk=pk).delete()
    return JsonResponse({
        'ok': True,
        'deleted': deleted,
        'unread_count': Notification.objects.filter(user=request.user, is_read=False).count(),
    })
