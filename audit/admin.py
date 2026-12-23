from django.contrib import admin
from django.http import HttpResponseRedirect

from .models import AuditEntry


@admin.register(AuditEntry)
class AuditEntryAdmin(admin.ModelAdmin):
    list_display = ("timestamp", "username", "action", "content_type", "object_repr", "ip_address")
    list_filter = ("action", "content_type", "timestamp")
    search_fields = ("username", "object_repr", "object_id", "ip_address")
    date_hierarchy = "timestamp"
    list_per_page = 100

    def changelist_view(self, request, extra_context=None):
        try:
            return super().changelist_view(request, extra_context)
        except OverflowError:  # an impossible date typed into the address
            return HttpResponseRedirect(request.path)

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
