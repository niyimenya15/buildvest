from decimal import Decimal

from django import forms

from buildvest.security import (
    IMAGE_CONTENT_TYPES,
    IMAGE_EXTENSIONS,
    MAX_IMAGE_UPLOAD_SIZE,
    MAX_PROOF_UPLOAD_SIZE,
    PROOF_CONTENT_TYPES,
    PROOF_EXTENSIONS,
    validate_uploaded_file,
)

from .models import (
    Equipment,
    EquipmentCategory,
    EquipmentInvestment,
    UserFeedback,
    WithdrawalRequest,
    WalletRecharge,
    WITHDRAWAL_MINIMUM_AMOUNT,
)


def validate_payment_proof_upload(upload):
    return validate_uploaded_file(
        upload,
        allowed_extensions=PROOF_EXTENSIONS,
        allowed_content_types=PROOF_CONTENT_TYPES,
        max_size=MAX_PROOF_UPLOAD_SIZE,
        label='Payment proof',
    )


def validate_image_upload(upload, *, label='Image'):
    return validate_uploaded_file(
        upload,
        allowed_extensions=IMAGE_EXTENSIONS,
        allowed_content_types=IMAGE_CONTENT_TYPES,
        max_size=MAX_IMAGE_UPLOAD_SIZE,
        label=label,
    )


class WalletPurchaseForm(forms.Form):
    shares = forms.IntegerField(min_value=1, widget=forms.NumberInput(attrs={
        'min': 1,
        'class': 'input',
        'placeholder': 'Number of shares',
        'data-share-input': 'true',
    }))

    def __init__(self, *args, equipment=None, **kwargs):
        self.equipment = equipment
        super().__init__(*args, **kwargs)
        if equipment:
            max_shares = min(equipment.max_shares, equipment.available_slots)
            self.fields['shares'].widget.attrs.update({
                'min': equipment.min_shares,
                'max': max_shares,
                'value': equipment.min_shares,
            })

    def clean_shares(self):
        shares = self.cleaned_data['shares']
        if self.equipment:
            max_shares = min(self.equipment.max_shares, self.equipment.available_slots)
            if shares < self.equipment.min_shares:
                raise forms.ValidationError(f'Minimum shares is {self.equipment.min_shares}.')
            if shares > max_shares:
                raise forms.ValidationError(f'Maximum available shares is {max_shares}.')
        return shares


class WalletRechargeForm(forms.ModelForm):
    class Meta:
        model = WalletRecharge
        fields = ['amount', 'payment_method']
        widgets = {
            'amount': forms.NumberInput(attrs={
                'class': 'input',
                'min': '1000',
                'step': '1000',
                'placeholder': 'Amount to recharge, e.g. 200000',
            }),
            'payment_method': forms.RadioSelect,
        }
        labels = {
            'amount': 'Recharge amount',
            'payment_method': 'Payment method',
        }

    def clean_amount(self):
        amount = self.cleaned_data['amount']
        if amount < Decimal('1000'):
            raise forms.ValidationError('Minimum recharge amount is TZS 1,000.')
        return amount


class WalletRechargeProofForm(forms.ModelForm):
    class Meta:
        model = WalletRecharge
        fields = ['payment_reference', 'payment_proof', 'transaction_message']
        widgets = {
            'payment_reference': forms.TextInput(attrs={
                'class': 'input',
                'placeholder': 'Transaction ID / receipt code',
            }),
            'payment_proof': forms.FileInput(attrs={
                'class': 'input',
                'accept': 'image/*,.pdf',
            }),
            'transaction_message': forms.Textarea(attrs={
                'class': 'input',
                'rows': 4,
                'placeholder': 'Paste your mobile money transaction message here',
            }),
        }
        labels = {
            'payment_reference': 'Transaction reference',
            'payment_proof': 'Receipt screenshot / proof',
            'transaction_message': 'Transaction message',
        }

    def clean_payment_proof(self):
        return validate_payment_proof_upload(self.cleaned_data.get('payment_proof'))

    def clean(self):
        cleaned = super().clean()
        payment_reference = (cleaned.get('payment_reference') or '').strip()
        transaction_message = (cleaned.get('transaction_message') or '').strip()
        payment_proof = cleaned.get('payment_proof') or getattr(self.instance, 'payment_proof', None)
        if not payment_reference and not transaction_message and not payment_proof:
            raise forms.ValidationError('Upload a receipt screenshot or paste the transaction message.')
        return cleaned


class StartPaymentForm(forms.Form):
    shares = forms.IntegerField(min_value=1, widget=forms.NumberInput(attrs={
        'min': 1,
        'class': 'input',
        'placeholder': 'Number of shares',
        'data-share-input': 'true',
    }))
    payment_method = forms.ChoiceField(choices=EquipmentInvestment.PaymentMethod.choices, widget=forms.RadioSelect)

    def __init__(self, *args, equipment=None, **kwargs):
        self.equipment = equipment
        super().__init__(*args, **kwargs)
        if equipment:
            max_shares = min(equipment.max_shares, equipment.available_slots)
            self.fields['shares'].widget.attrs.update({
                'min': equipment.min_shares,
                'max': max_shares,
                'value': equipment.min_shares,
            })

    def clean_shares(self):
        shares = self.cleaned_data['shares']
        if self.equipment:
            max_shares = min(self.equipment.max_shares, self.equipment.available_slots)
            if shares < self.equipment.min_shares:
                raise forms.ValidationError(f'Minimum shares is {self.equipment.min_shares}.')
            if shares > max_shares:
                raise forms.ValidationError(f'Maximum available shares is {max_shares}.')
        return shares


class PaymentProofForm(forms.ModelForm):
    class Meta:
        model = EquipmentInvestment
        fields = ['payment_reference', 'payment_proof', 'transaction_message']
        widgets = {
            'payment_reference': forms.TextInput(attrs={
                'class': 'input',
                'placeholder': 'Transaction ID / receipt code',
            }),
            'payment_proof': forms.FileInput(attrs={
                'class': 'input',
                'accept': 'image/*,.pdf',
            }),
            'transaction_message': forms.Textarea(attrs={
                'class': 'input',
                'rows': 4,
                'placeholder': 'Paste your mobile money transaction message here',
            }),
        }
        labels = {
            'payment_reference': 'Transaction reference',
            'payment_proof': 'Receipt screenshot / proof',
            'transaction_message': 'Transaction message',
        }

    def clean_payment_proof(self):
        return validate_payment_proof_upload(self.cleaned_data.get('payment_proof'))

    def clean(self):
        cleaned = super().clean()
        payment_reference = (cleaned.get('payment_reference') or '').strip()
        transaction_message = (cleaned.get('transaction_message') or '').strip()
        payment_proof = cleaned.get('payment_proof') or getattr(self.instance, 'payment_proof', None)
        if not payment_reference and not transaction_message and not payment_proof:
            raise forms.ValidationError('Please upload a receipt screenshot or paste the transaction message.')
        return cleaned

class EquipmentInvestmentForm(forms.ModelForm):
    class Meta:
        model = EquipmentInvestment
        fields = ['shares', 'payment_method', 'payment_reference', 'transaction_message', 'payment_proof']
        widgets = {
            'shares': forms.NumberInput(attrs={
                'min': 1,
                'class': 'input',
                'placeholder': 'Number of shares',
                'data-share-input': 'true',
            }),
            'payment_method': forms.RadioSelect(attrs={'class': 'payment-method-radio'}),
            'payment_reference': forms.TextInput(attrs={
                'class': 'input',
                'placeholder': 'Transaction ID / receipt code',
            }),
            'transaction_message': forms.Textarea(attrs={
                'class': 'input',
                'rows': 4,
                'placeholder': 'Paste your mobile money transaction message here',
            }),
            'payment_proof': forms.FileInput(attrs={
                'class': 'input',
                'accept': 'image/*,.pdf',
            }),
        }
        labels = {
            'shares': 'Shares',
            'payment_method': 'Payment method',
            'payment_reference': 'Transaction reference',
            'transaction_message': 'Transaction message',
            'payment_proof': 'Receipt screenshot / proof',
        }

    def __init__(self, *args, equipment=None, **kwargs):
        self.equipment = equipment
        super().__init__(*args, **kwargs)
        self.fields['payment_method'].required = True
        self.fields['payment_reference'].required = False
        self.fields['transaction_message'].required = False
        self.fields['payment_proof'].required = False
        if equipment:
            self.fields['shares'].widget.attrs.update({
                'min': equipment.min_shares,
                'max': min(equipment.max_shares, equipment.available_slots),
                'value': equipment.min_shares,
            })
            self.fields['shares'].help_text = f'Min {equipment.min_shares}, max {min(equipment.max_shares, equipment.available_slots)} shares.'

    def clean_payment_proof(self):
        return validate_payment_proof_upload(self.cleaned_data.get('payment_proof'))

    def clean_shares(self):
        shares = self.cleaned_data['shares']
        if self.equipment:
            if shares < self.equipment.min_shares:
                raise forms.ValidationError(f'Minimum shares is {self.equipment.min_shares}.')
            if shares > self.equipment.max_shares:
                raise forms.ValidationError(f'Maximum shares is {self.equipment.max_shares}.')
            if shares > self.equipment.available_slots:
                raise forms.ValidationError('Not enough available slots.')
        return shares

    def clean(self):
        cleaned = super().clean()
        payment_reference = (cleaned.get('payment_reference') or '').strip()
        transaction_message = (cleaned.get('transaction_message') or '').strip()
        payment_proof = cleaned.get('payment_proof')
        if not payment_reference and not transaction_message and not payment_proof:
            raise forms.ValidationError('Please upload a receipt screenshot or paste the transaction message.')
        return cleaned


class WithdrawalRequestForm(forms.ModelForm):
    class Meta:
        model = WithdrawalRequest
        fields = ['amount', 'method', 'account_name', 'account_number']
        widgets = {
            'amount': forms.NumberInput(attrs={'class': 'input', 'min': '20000', 'step': '1000'}),
            'method': forms.Select(attrs={'class': 'input'}),
            'account_name': forms.TextInput(attrs={
                'class': 'input',
                'placeholder': 'Registered mobile money name, e.g. Sabrina Abdallah Nzige',
            }),
            'account_number': forms.TextInput(attrs={
                'class': 'input',
                'placeholder': 'Phone number to receive funds, e.g. 07XXXXXXXX',
            }),
        }
        labels = {
            'amount': 'Amount to withdraw',
            'method': 'Receiving network',
            'account_name': 'Registered name on receiving number',
            'account_number': 'Receiving phone number',
        }
        help_texts = {
            'amount': 'Minimum withdrawal amount is TZS 20,000.',
            'method': 'Choose where admin should send your withdrawal.',
            'account_name': 'Use the exact name registered on this mobile money number.',
            'account_number': 'You may use a different number from the one used at registration.',
        }

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_amount(self):
        amount = self.cleaned_data['amount']
        if amount < WITHDRAWAL_MINIMUM_AMOUNT:
            raise forms.ValidationError(f'Minimum withdrawal amount is TZS {WITHDRAWAL_MINIMUM_AMOUNT:,.0f}.')
        if self.user:
            from .services import withdrawable_amount
            available = withdrawable_amount(self.user)
            if amount > available:
                raise forms.ValidationError(
                    f'Amount exceeds your currently withdrawable balance. Available now: TZS {available:,.0f}.'
                )
        return amount

    def clean_account_number(self):
        number = (self.cleaned_data.get('account_number') or '').strip()
        digits = ''.join(ch for ch in number if ch.isdigit())
        if len(digits) < 9:
            raise forms.ValidationError('Enter a valid mobile money phone number.')
        return number


class UserFeedbackForm(forms.ModelForm):
    class Meta:
        model = UserFeedback
        fields = ['display_name', 'phone', 'message', 'reference_image']
        widgets = {
            'display_name': forms.TextInput(attrs={
                'class': 'input',
                'placeholder': 'Your name',
                'maxlength': '140',
            }),
            'phone': forms.TextInput(attrs={
                'class': 'input',
                'placeholder': 'Phone number (optional)',
                'maxlength': '30',
            }),
            'message': forms.Textarea(attrs={
                'class': 'input',
                'rows': 4,
                'placeholder': 'Write your feedback or BuildVest experience...',
                'maxlength': '800',
            }),
            'reference_image': forms.FileInput(attrs={
                'class': 'input',
                'accept': 'image/*',
            }),
        }
        labels = {
            'display_name': 'Name',
            'phone': 'Phone number',
            'message': 'Your feedback',
            'reference_image': 'Reference image (optional)',
        }
        help_texts = {
            'reference_image': 'Optional: upload a screenshot/reference image of payment or payout experience.',
        }

    def clean_reference_image(self):
        return validate_image_upload(self.cleaned_data.get('reference_image'), label='Feedback image')

    def clean_message(self):
        message = (self.cleaned_data.get('message') or '').strip()
        if len(message) < 8:
            raise forms.ValidationError('Please write a short but clear feedback message.')
        return message


class EquipmentForm(forms.ModelForm):
    class Meta:
        model = Equipment
        fields = [
            'name', 'category', 'image', 'description', 'location', 'price_per_share',
            'daily_interest_rate', 'total_slots', 'sold_slots', 'min_shares', 'max_shares',
            'risk_level', 'badge', 'featured', 'is_active',
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'input', 'placeholder': 'Equipment name'}),
            'category': forms.Select(attrs={'class': 'input'}),
            'image': forms.FileInput(attrs={'class': 'input', 'accept': 'image/*'}),
            'description': forms.TextInput(attrs={'class': 'input', 'maxlength': 260, 'placeholder': 'Short equipment description'}),
            'location': forms.TextInput(attrs={'class': 'input', 'placeholder': 'Location'}),
            'price_per_share': forms.NumberInput(attrs={'class': 'input', 'min': '0', 'step': '1000'}),
            'daily_interest_rate': forms.NumberInput(attrs={'class': 'input', 'min': '0', 'step': '0.01'}),
            'total_slots': forms.NumberInput(attrs={'class': 'input', 'min': '1'}),
            'sold_slots': forms.NumberInput(attrs={'class': 'input', 'min': '0'}),
            'min_shares': forms.NumberInput(attrs={'class': 'input', 'min': '1'}),
            'max_shares': forms.NumberInput(attrs={'class': 'input', 'min': '1'}),
            'risk_level': forms.Select(attrs={'class': 'input'}),
            'badge': forms.TextInput(attrs={'class': 'input', 'placeholder': 'Daily returns'}),
        }
        help_texts = {
            'image': 'Upload or replace the equipment image shown to investors.',
            'price_per_share': 'Examples: 30000, 50000, 80000, 100000, 150000, 200000.',
            'daily_interest_rate': 'Daily return percentage. Use 8 for 30k/50k/80k, 10 from 100k upwards.',
        }

    def clean_image(self):
        return validate_image_upload(self.cleaned_data.get('image'), label='Equipment image')

    def clean(self):
        cleaned = super().clean()
        total_slots = cleaned.get('total_slots') or 0
        sold_slots = cleaned.get('sold_slots') or 0
        min_shares = cleaned.get('min_shares') or 1
        max_shares = cleaned.get('max_shares') or 1
        if sold_slots > total_slots:
            raise forms.ValidationError('Sold slots cannot be greater than total slots.')
        if max_shares < min_shares:
            raise forms.ValidationError('Max shares cannot be lower than min shares.')
        return cleaned


class EquipmentCategoryForm(forms.ModelForm):
    class Meta:
        model = EquipmentCategory
        fields = ['name', 'description', 'icon']
