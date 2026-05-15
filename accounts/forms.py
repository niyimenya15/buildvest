import re

from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User

from buildvest.security import IMAGE_CONTENT_TYPES, IMAGE_EXTENSIONS, MAX_IMAGE_UPLOAD_SIZE, validate_uploaded_file

from .models import Profile


class RegisterForm(forms.Form):
    full_name = forms.CharField(
        max_length=150,
        label='Full name',
        help_text='Enter at least two official names.',
        widget=forms.TextInput(attrs={
            'placeholder': 'Example: John Michael',
            'autocomplete': 'name',
        }),
    )
    phone = forms.CharField(
        max_length=30,
        label='Phone number',
        help_text='Use your active phone number. You will use this number to log in.',
        widget=forms.TextInput(attrs={
            'placeholder': 'Example: 0712345678',
            'autocomplete': 'tel',
            'inputmode': 'tel',
        }),
    )
    password1 = forms.CharField(
        label='Password',
        help_text='Use at least 8 characters. Avoid common or numeric-only passwords.',
        strip=False,
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Create password',
            'autocomplete': 'new-password',
        }),
    )
    password2 = forms.CharField(
        label='Confirm password',
        strip=False,
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Repeat password',
            'autocomplete': 'new-password',
        }),
    )
    detected_referral_code = forms.CharField(required=False, widget=forms.HiddenInput())

    def _normalize_phone(self, phone):
        phone = (phone or '').strip()
        phone = re.sub(r'\s+', '', phone)
        phone = phone.replace('-', '')
        return phone

    def clean_full_name(self):
        full_name = ' '.join((self.cleaned_data.get('full_name') or '').split())
        if len(full_name.split()) < 2:
            raise forms.ValidationError('Enter at least two names.')
        return full_name

    def clean_phone(self):
        phone = self._normalize_phone(self.cleaned_data.get('phone'))
        if not re.fullmatch(r'\+?\d{9,15}', phone):
            raise forms.ValidationError('Enter a valid phone number, for example 0712345678.')
        if User.objects.filter(username=phone).exists():
            raise forms.ValidationError('An account with this phone number already exists.')
        return phone

    def clean_detected_referral_code(self):
        code = (self.cleaned_data.get('detected_referral_code') or '').strip().upper()
        if code and not Profile.objects.filter(referral_code=code).exists():
            return ''
        return code

    def clean(self):
        cleaned_data = super().clean()
        password1 = cleaned_data.get('password1')
        password2 = cleaned_data.get('password2')
        if password1 and password2 and password1 != password2:
            self.add_error('password2', 'Passwords do not match.')
        if password1:
            temp_user = User(username=cleaned_data.get('phone') or '')
            password_validation.validate_password(password1, temp_user)
        return cleaned_data

    def save(self, referral_code=None):
        full_name = self.cleaned_data['full_name']
        phone = self.cleaned_data['phone']
        password = self.cleaned_data['password1']
        code = (referral_code or self.cleaned_data.get('detected_referral_code') or '').strip().upper()

        user = User.objects.create_user(
            username=phone,
            password=password,
            email='',
            first_name=full_name,
        )

        profile = user.profile
        profile.phone = phone
        if code:
            inviter_profile = Profile.objects.filter(referral_code=code).select_related('user').first()
            if inviter_profile and inviter_profile.user != user:
                profile.referred_by = inviter_profile.user
        profile.save()
        return user


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['phone', 'city', 'avatar']
        widgets = {
            'phone': forms.TextInput(attrs={'class': 'input', 'placeholder': 'Primary phone number'}),
            'city': forms.TextInput(attrs={'class': 'input', 'placeholder': 'City'}),
            'avatar': forms.FileInput(attrs={'class': 'input', 'accept': 'image/*'}),
        }
        labels = {
            'phone': 'Primary phone number',
        }
        help_texts = {
            'phone': 'Withdrawal receiving details are entered directly on every withdrawal request.',
        }


    def clean_avatar(self):
        return validate_uploaded_file(
            self.cleaned_data.get('avatar'),
            allowed_extensions=IMAGE_EXTENSIONS,
            allowed_content_types=IMAGE_CONTENT_TYPES,
            max_size=MAX_IMAGE_UPLOAD_SIZE,
            label='Avatar',
        )


class StyledAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        label='Phone number',
        widget=forms.TextInput(attrs={
            'autofocus': True,
            'autocomplete': 'tel',
            'placeholder': 'Enter your phone number',
        }),
    )
