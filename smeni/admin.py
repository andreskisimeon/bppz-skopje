from django.contrib import admin

from .models import Postavki, Praznik, Smena


@admin.register(Smena)
class SmenaAdmin(admin.ModelAdmin):
    list_display = ("broj", "naziv", "komandir", "telegram_chat_id")
    raw_id_fields = ("komandir",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Postavki)
class PostavkiAdmin(admin.ModelAdmin):
    list_display = ("anchor",)

    def has_add_permission(self, request):
        return not Postavki.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Praznik)
class PraznikAdmin(admin.ModelAdmin):
    list_display = ("naziv", "den", "mesec", "godina", "vid", "veroispoved", "nacionalnost")
    list_filter = ("vid", "godina", "veroispoved", "nacionalnost")
    search_fields = ("naziv",)
