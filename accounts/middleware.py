from urllib.parse import urlsplit

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect
from django.urls import reverse

# Paths reachable before the login is complete. Everything else needs password + 2-step.
PUBLIC_PREFIXES = ("/static/", "/robots.txt", "/favicon.ico")
LOGIN_FLOW_NAMES = (
    "accounts:login",
    "accounts:logout",
    "accounts:verify",
    "accounts:setup",
    "accounts:password_change",
)


class RequireTwoStepMiddleware:
    """
    Deny every page unless the user passed both login steps.

    Order of steps: password -> authenticator code (enrol on first login) ->
    forced password change if the administrator set a temporary password.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self._flow_paths = None

    def flow_paths(self):
        if self._flow_paths is None:
            self._flow_paths = {reverse(name) for name in LOGIN_FLOW_NAMES}
        return self._flow_paths

    def __call__(self, request):
        from django.conf import settings

        if not settings.TWO_STEP_REQUIRED and request.user.is_authenticated:
            # Demo without the authenticator app: the password step counts as complete.
            request.user.is_verified = lambda: True
        path = request.path
        if path.startswith(PUBLIC_PREFIXES):
            return self.get_response(request)

        user = request.user
        in_flow = path in self.flow_paths()

        if not user.is_authenticated:
            if in_flow and path != reverse("accounts:password_change"):
                return self.get_response(request)
            back = request.get_full_path()  # keeps ?a=1&b=2
            if request.method == "POST":  # the login ran out before saving: say so, and return to the page, not the action
                referer = urlsplit(request.headers.get("referer", ""))
                back = referer.path or "/" if referer.netloc == request.get_host() else "/"
                messages.warning(request, "Најавата истече, па последното не е зачувано. За да го видите внесениот текст, "
                                          "вратете се со копчето „Назад“ на прелистувачот и копирајте го.")
            return redirect_to_login(back, reverse("accounts:login"))

        if not user.is_verified():
            if in_flow:
                return self.get_response(request)
            return redirect(next_login_step(user))

        if user.must_change_password and path not in self.flow_paths():
            return redirect("accounts:password_change")

        return self.get_response(request)


def next_login_step(user):
    from django.conf import settings
    from django_otp import devices_for_user

    if not settings.TWO_STEP_REQUIRED:
        return reverse("core:home")

    if any(True for _ in devices_for_user(user, confirmed=True)):
        return reverse("accounts:verify")
    return reverse("accounts:setup")
