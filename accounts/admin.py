from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django_otp.plugins.otp_totp.models import TOTPDevice

from audit.log import log
from audit.models import AuditEntry

from .models import User


# The device admin shows secret keys and lets anyone with access attach a device
# to another user's account. Devices are managed only through the login flow and
# the "reset" action below.
if admin.site.is_registered(TOTPDevice):
    admin.site.unregister(TOTPDevice)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "first_name", "last_name", "roles", "smena", "two_step", "is_active", "last_login")
    list_filter = ("groups", "is_active", "is_staff")
    actions = ["reset_two_step"]
    fieldsets = (
        (None, {"fields": ("username", "password", "must_change_password")}),
        ("Лични податоци", {"fields": ("first_name", "last_name", "email")}),
        ("Улоги и пристап", {"fields": ("is_active", "groups", "smena", "is_staff", "is_superuser", "user_permissions")}),
        ("Датуми", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("username", "first_name", "last_name", "password1", "password2", "groups", "smena", "is_staff"),
                "description": (
                    "Внесете привремена лозинка и предајте ја лично. При првата најава корисникот "
                    "поставува апликација за автентикација и мора да ја смени лозинката."
                ),
            },
        ),
    )
    readonly_fields = ("last_login", "date_joined")

    @admin.display(description="Улоги")
    def roles(self, obj):
        return ", ".join(g.name for g in obj.groups.all()) or "—"

    @admin.display(description="2 чекори", boolean=True)
    def two_step(self, obj):
        return TOTPDevice.objects.filter(user=obj, confirmed=True).exists()

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("groups")

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if not request.user.is_superuser:
            # Only a superuser may grant superuser status or individual permissions.
            fields += ["is_superuser", "user_permissions"]
        return fields

    def has_change_permission(self, request, obj=None):
        # Only a superuser may change a superuser (password, 2-step reset): otherwise an Administrator could
        # reset the superuser's password and log in as them.
        if obj is not None and obj.is_superuser and not request.user.is_superuser:
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        # Accounts are deactivated, never deleted, so the audit log keeps its references.
        return False

    @admin.action(description="Ресетирај ја апликацијата за автентикација (нова поставка при следна најава)")
    def reset_two_step(self, request, queryset):
        if not request.user.is_superuser:
            queryset = queryset.filter(is_superuser=False)
        for user in queryset:
            deleted, _ = TOTPDevice.objects.filter(user=user).delete()
            if deleted:
                log(AuditEntry.Action.TWO_STEP_RESET, user, request=request)
        messages.success(request, f"Ресетирано за {queryset.count()} корисник(ци).")

    def user_change_password(self, request, id, form_url=""):
        response = super().user_change_password(request, id, form_url)
        if request.method == "POST" and response.status_code == 302:
            user = self.get_object(request, id)
            user.must_change_password = True
            user.save(update_fields=["must_change_password"])
            log(AuditEntry.Action.PASSWORD_CHANGED, user, request=request)
        return response
