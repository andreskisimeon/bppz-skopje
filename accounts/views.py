import base64
from io import BytesIO

import qrcode
import qrcode.image.svg
from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django_otp import login as otp_login
from django_otp.plugins.otp_totp.models import TOTPDevice

from audit.log import log
from audit.models import AuditEntry

from .forms import TokenForm
from .middleware import next_login_step

NEXT_KEY = "login_next"


def _finish_login(request):
    if request.user.must_change_password:
        return redirect("accounts:password_change")
    target = request.session.pop(NEXT_KEY, "")
    if target and url_has_allowed_host_and_scheme(target, {request.get_host()}, request.is_secure()):
        return redirect(target)
    return redirect("core:home")


class LoginView(auth_views.LoginView):
    """Step 1: username and password (failed attempts are counted by django-axes)."""

    template_name = "accounts/login.html"
    redirect_authenticated_user = False

    def get(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            if request.user.is_verified():
                return redirect("core:home")
            return redirect(next_login_step(request.user))
        return super().get(request, *args, **kwargs)

    def form_valid(self, form):
        next_url = self.get_redirect_url()
        super().form_valid(form)  # logs in, rotates the session key
        if next_url:
            self.request.session[NEXT_KEY] = next_url
        from django.conf import settings

        if not settings.TWO_STEP_REQUIRED:
            self.request.user.is_verified = lambda: True
            return _finish_login(self.request)
        return redirect(next_login_step(self.request.user))


def _confirmed_device(user):
    return TOTPDevice.objects.filter(user=user, confirmed=True).first()


def _check_token(request, device, token):
    """Throttled check of a code. Returns an error message, or None when the code is right."""
    allowed, info = device.verify_is_allowed()
    if not allowed:
        wait = ""
        if info and info.get("locked_until"):
            wait = f" Обидете се повторно по {info['locked_until'].astimezone():%H:%M:%S}."
        return "Премногу погрешни кодови." + wait
    if device.verify_token(token):
        return None
    log(AuditEntry.Action.LOGIN_2STEP_FAILED, request.user, request=request)
    return "Погрешен код. Проверете дали часовникот на телефонот е точен."


@never_cache
@sensitive_post_parameters("token")
def verify(request):
    """Step 2: six-digit code from the authenticator app."""
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    if request.user.is_verified():
        return _finish_login(request)
    device = _confirmed_device(request.user)
    if device is None:
        return redirect("accounts:setup")

    form = TokenForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        error = _check_token(request, device, form.cleaned_data["token"])
        if error is None:
            otp_login(request, device)
            log(AuditEntry.Action.LOGIN_2STEP, request.user, request=request)
            return _finish_login(request)
        form.add_error("token", error)
    return render(request, "accounts/verify.html", {"form": form})


def _qr_svg(data):
    img = qrcode.make(data, image_factory=qrcode.image.svg.SvgPathImage, box_size=8, border=2)
    buf = BytesIO()
    img.save(buf)
    return buf.getvalue().decode()


@never_cache
@sensitive_post_parameters("token")
def setup(request):
    """First login: connect an authenticator app (Google/Microsoft Authenticator, FreeOTP...)."""
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    if request.user.is_verified():  # also when the second step is switched off (demo)
        return _finish_login(request)
    if _confirmed_device(request.user) is not None:
        return redirect("accounts:verify")

    device = TOTPDevice.objects.filter(user=request.user, confirmed=False).first()
    if device is None:
        device = TOTPDevice.objects.create(user=request.user, name="Апликација за автентикација", confirmed=False)

    form = TokenForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        error = _check_token(request, device, form.cleaned_data["token"])
        if error is None:
            device.confirmed = True
            device.save(update_fields=["confirmed"])
            otp_login(request, device)
            log(AuditEntry.Action.TWO_STEP_ENROLLED, request.user, request=request)
            messages.success(request, "Апликацијата за автентикација е поврзана.")
            return _finish_login(request)
        form.add_error("token", error)

    # Base32 secret, for typing into the app when the QR code cannot be scanned.
    secret_b32 = base64.b32encode(device.bin_key).decode().rstrip("=")
    return render(
        request,
        "accounts/setup.html",
        {
            "form": form,
            "qr_svg": _qr_svg(device.config_url),
            "secret": " ".join(secret_b32[i : i + 4] for i in range(0, len(secret_b32), 4)),
        },
    )


def is_shared_demo_account(user):
    from django.conf import settings

    return settings.DEMO_MODE and user.username.startswith("demo-")


class PasswordChangeView(auth_views.PasswordChangeView):
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("core:home")

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("accounts:login")
        if not request.user.is_verified():
            return redirect(next_login_step(request.user))
        if is_shared_demo_account(request.user):
            messages.info(request, "Демо сметките се заеднички: лозинката не може да се менува.")
            return redirect("core:home")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        user = self.request.user
        if user.must_change_password:
            user.must_change_password = False
            user.save(update_fields=["must_change_password"])
        log(AuditEntry.Action.PASSWORD_CHANGED, user, request=self.request)
        messages.success(self.request, "Лозинката е сменета.")
        return response


class LogoutView(auth_views.LogoutView):
    pass
