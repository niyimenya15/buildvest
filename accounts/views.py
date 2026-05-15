from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme

from buildvest.security import rate_limit_response

from .forms import ProfileForm, RegisterForm, StyledAuthenticationForm
from .models import Profile


class UserLoginView(LoginView):
    template_name = 'accounts/login.html'
    authentication_form = StyledAuthenticationForm

    def dispatch(self, request, *args, **kwargs):
        limited = rate_limit_response(request, 'login', limit=8, window=900)
        if limited:
            return limited
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        url = self.get_redirect_url()
        if url:
            return url
        if self.request.user.is_staff:
            return reverse_lazy('investments:staff_dashboard')
        return reverse_lazy('investments:dashboard')


class UserLogoutView(LogoutView):
    next_page = reverse_lazy('investments:home')


def register(request):
    limited = rate_limit_response(request, 'register', limit=6, window=900)
    if limited:
        return limited

    redirect_to = request.POST.get('next') or request.GET.get('next') or ''
    if redirect_to and not url_has_allowed_host_and_scheme(
        url=redirect_to,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        redirect_to = ''

    referral_code = ''
    referral_inviter = None

    incoming_ref = (request.GET.get('ref') or '').strip().upper()
    if incoming_ref:
        inviter_profile = Profile.objects.filter(referral_code=incoming_ref).select_related('user').first()
        if inviter_profile:
            request.session['pending_referral_code'] = incoming_ref
            referral_code = incoming_ref
            referral_inviter = inviter_profile.user
        else:
            request.session.pop('pending_referral_code', None)
    else:
        referral_code = (request.session.get('pending_referral_code') or '').strip().upper()
        if referral_code:
            inviter_profile = Profile.objects.filter(referral_code=referral_code).select_related('user').first()
            if inviter_profile:
                referral_inviter = inviter_profile.user
            else:
                referral_code = ''
                request.session.pop('pending_referral_code', None)

    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save(referral_code=referral_code)
            request.session.pop('pending_referral_code', None)
            login(request, user)
            messages.success(request, 'Welcome to BuildVest. Your account is ready.')
            return redirect(redirect_to or 'investments:dashboard')
    else:
        initial = {}
        if referral_code:
            initial['detected_referral_code'] = referral_code
        form = RegisterForm(initial=initial)

    return render(request, 'accounts/register.html', {
        'form': form,
        'referral_code': referral_code,
        'referral_inviter': referral_inviter,
        'next_url': redirect_to,
    })


@login_required
def profile(request):
    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=request.user.profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('accounts:profile')
    else:
        form = ProfileForm(instance=request.user.profile)
    return render(request, 'accounts/profile.html', {'form': form})
