from django.contrib import admin
from django.contrib.admin.apps import AdminConfig
from django.shortcuts import redirect
from django.urls import reverse


class BrigadeAdminSite(admin.AdminSite):
    site_header = "Администрација"
    site_title = "Администрација"
    index_title = "Шифри, корисници и дневник"

    def has_permission(self, request):
        # Same 2-step requirement as the rest of the system.
        return super().has_permission(request) and request.user.is_verified()

    def login(self, request, extra_context=None):
        from django.core.exceptions import PermissionDenied

        if request.user.is_authenticated and request.user.is_verified():
            # Logged in, but not allowed in the admin panel: say so instead of a silent redirect.
            raise PermissionDenied
        # One login page for the whole system.
        from django.contrib.auth.views import redirect_to_login

        return redirect_to_login(request.GET.get("next", reverse("admin:index")), reverse("accounts:login"))


    def password_change(self, request, extra_context=None):
        # Use the audited password change page (it also clears "must change password").
        return redirect("accounts:password_change")

    def get_app_list(self, request, app_label=None):
        apps = super().get_app_list(request, app_label)
        for app in apps:
            if app["app_label"] == "codebooks":
                # Paper-form order (as in Access), not alphabetical.
                from codebooks.models import CODEBOOK_MODELS

                order = {m._meta.object_name: i for i, m in enumerate(CODEBOOK_MODELS)}
                app["models"].sort(key=lambda m: order.get(m["object_name"], 999))
        return apps


class BrigadeAdminConfig(AdminConfig):
    default_site = "core.admin_site.BrigadeAdminSite"
