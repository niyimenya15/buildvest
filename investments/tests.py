from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from .forms import WithdrawalRequestForm
from .models import DailyAllocation, Equipment, EquipmentCategory, EquipmentInvestment, WithdrawalRequest
from .services import post_daily_allocations, withdrawable_amount


class DailyAllocationRuleTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='0712345678', password='StrongPass123!')
        self.admin = User.objects.create_user(username='admin', password='StrongPass123!', is_staff=True)
        self.category = EquipmentCategory.objects.create(name='Test Allocation Machines')
        self.equipment = Equipment.objects.create(
            name='Mini Excavator',
            category=self.category,
            price_per_share=Decimal('50000.00'),
            daily_interest_rate=Decimal('10.00'),
            total_slots=100,
            sold_slots=0,
            min_shares=1,
            max_shares=10,
        )

    def _investment(self, started_at):
        return EquipmentInvestment.objects.create(
            user=self.user,
            equipment=self.equipment,
            shares=2,
            status=EquipmentInvestment.Status.ACTIVE,
            payment_method=EquipmentInvestment.PaymentMethod.WALLET,
            approved_at=started_at,
            started_at=started_at,
        )

    def test_daily_allocation_waits_for_24_hours(self):
        investment = self._investment(timezone.now() - timedelta(hours=23, minutes=30))

        created = post_daily_allocations(admin_user=self.admin)
        self.assertEqual(created, [])
        self.assertEqual(DailyAllocation.objects.count(), 0)

        investment.started_at = timezone.now() - timedelta(hours=25)
        investment.approved_at = investment.started_at
        investment.save(update_fields=['started_at', 'approved_at', 'updated_at'])

        created = post_daily_allocations(admin_user=self.admin)
        self.assertEqual(len(created), 1)
        investment.refresh_from_db()
        self.user.profile.refresh_from_db()
        self.assertEqual(investment.allocation_count, 1)
        self.assertEqual(self.user.profile.wallet_balance, Decimal('10000.00'))

        duplicate = post_daily_allocations(admin_user=self.admin)
        self.assertEqual(duplicate, [])
        self.assertEqual(DailyAllocation.objects.count(), 1)

    def test_next_allocation_uses_last_posted_allocation_time(self):
        investment = self._investment(timezone.now() - timedelta(hours=25))
        first = post_daily_allocations(admin_user=self.admin)
        self.assertEqual(len(first), 1)

        DailyAllocation.objects.filter(pk=first[0].pk).update(posted_at=timezone.now() - timedelta(hours=25))
        second = post_daily_allocations(
            admin_user=self.admin,
            allocation_date=timezone.localdate() + timedelta(days=1),
        )
        self.assertEqual(len(second), 1)
        investment.refresh_from_db()
        self.assertEqual(investment.allocation_count, 2)


class WithdrawalMinimumRuleTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='0799999999', password='StrongPass123!')
        self.user.profile.wallet_balance = Decimal('25000.00')
        self.user.profile.save(update_fields=['wallet_balance'])

    def _form(self, amount):
        return WithdrawalRequestForm(
            data={
                'amount': str(amount),
                'method': WithdrawalRequest.Method.MPESA,
                'account_name': 'Sabrina Abdallah Nzige',
                'account_number': '0712345678',
            },
            user=self.user,
        )

    def test_minimum_withdrawal_is_20000(self):
        below_minimum = self._form(Decimal('19999.00'))
        self.assertFalse(below_minimum.is_valid())
        self.assertIn('Minimum withdrawal amount is TZS 20,000', below_minimum.errors['amount'][0])

        at_minimum = self._form(Decimal('20000.00'))
        self.assertTrue(at_minimum.is_valid(), at_minimum.errors)

    def test_pending_withdrawals_are_reserved_from_available_balance(self):
        WithdrawalRequest.objects.create(
            user=self.user,
            amount=Decimal('10000.00'),
            method=WithdrawalRequest.Method.MPESA,
            account_name='Investor Name',
            account_number='0712345678',
            status=WithdrawalRequest.Status.PENDING,
        )
        self.assertEqual(withdrawable_amount(self.user), Decimal('15000.00'))

        form = self._form(Decimal('20000.00'))
        self.assertFalse(form.is_valid())
        self.assertIn('Available now: TZS 15,000', form.errors['amount'][0])
