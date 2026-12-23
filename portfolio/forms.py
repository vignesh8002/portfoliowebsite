"""Forms for the public portfolio site and the staff dashboard."""

import hashlib
import logging

from django import forms
from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm
from django.core.cache import cache
from django.utils.translation import gettext_lazy as _

from .models import ContactMessage

logger = logging.getLogger('portfolio.security')

# --- Login throttling (shared by dashboard and Django Admin logins) ----------
# Cache-backed counters keyed by a hash of (client IP, normalized username):
# after LOGIN_MAX_FAILURES failures inside the window, further attempts are
# rejected for LOGIN_LOCKOUT_SECONDS without extending the lock (so attackers
# cannot keep a victim locked out forever). The same generic error is shown
# whether or not the username exists. NOTE: the default cache is per-process
# (locmem); with multiple Gunicorn workers the counters are per-worker —
# point Django's cache at Redis/memcached in production for shared counts.

LOGIN_MAX_FAILURES = 5
LOGIN_WINDOW_SECONDS = 900
LOGIN_LOCKOUT_SECONDS = 900


def _client_ip(request):
    if request is None:
        return 'unknown'
    if getattr(settings, 'SECURE_PROXY_SSL_HEADER', None):
        forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
        if forwarded:
            return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '') or 'unknown'


def _throttle_keys(request, username):
    raw = f"{_client_ip(request)}|{(username or '').strip().lower()}"
    digest = hashlib.sha256(raw.encode()).hexdigest()[:32]
    return f'login-fails:{digest}', f'login-lock:{digest}'


class RateLimitedAuthenticationForm(AuthenticationForm):
    """AuthenticationForm with temporary lockout after repeated failures."""

    def clean(self):
        username = (self.data.get('username') or '').strip()
        request = getattr(self, 'request', None)
        fails_key, lock_key = _throttle_keys(request, username)
        if cache.get(lock_key):
            logger.warning('login_locked username=%s ip=%s', username, _client_ip(request))
            raise forms.ValidationError(
                _('Too many failed sign-in attempts. Please try again later.'),
                code='too_many_attempts',
            )
        try:
            cleaned = super().clean()
        except forms.ValidationError:
            logger.warning('login_failed username=%s ip=%s', username, _client_ip(request))
            count = cache.get(fails_key, 0)
            if count == 0:
                cache.set(fails_key, 1, timeout=LOGIN_WINDOW_SECONDS)
                count = 1
            else:
                try:
                    count = cache.incr(fails_key)
                except ValueError:
                    cache.set(fails_key, 1, timeout=LOGIN_WINDOW_SECONDS)
                    count = 1
            if count >= LOGIN_MAX_FAILURES:
                cache.set(lock_key, True, timeout=LOGIN_LOCKOUT_SECONDS)
                logger.warning('login_lockout_started username=%s ip=%s failures=%s', username, _client_ip(request), count)
            raise
        cache.delete(fails_key)
        cache.delete(lock_key)
        return cleaned


class ContactForm(forms.ModelForm):
    """Contact-form fields with explicit labels for accessible rendering.

    Includes a hidden honeypot field (``company``): legitimate visitors
    never see or fill it, simple bots do — submissions filling it are
    silently dropped by the view.
    """

    company = forms.CharField(
        required=False,
        label='',
        widget=forms.HiddenInput(attrs={'tabindex': '-1', 'autocomplete': 'off'}),
    )

    class Meta:
        model = ContactMessage
        fields = ('name', 'email', 'subject', 'message')
        labels = {
            'name': 'Your name',
            'email': 'Email address',
            'subject': 'Subject (optional)',
            'message': 'Message',
        }
        widgets = {
            'name': forms.TextInput(attrs={'autocomplete': 'name', 'placeholder': 'Your name'}),
            'email': forms.EmailInput(attrs={'autocomplete': 'email', 'placeholder': 'you@example.com'}),
            'subject': forms.TextInput(attrs={'placeholder': 'Subject'}),
            'message': forms.Textarea(
                attrs={'rows': 5, 'placeholder': 'Write your message…', 'maxlength': 5000}
            ),
        }

    def clean_message(self):
        message = (self.cleaned_data.get('message') or '').replace('\x00', '').strip()
        if len(message) > 5000:
            raise forms.ValidationError('Please keep your message under 5,000 characters.')
        return message
