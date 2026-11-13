from django.contrib import admin

from .models import CODEBOOK_MODELS


class CodebookAdmin(admin.ModelAdmin):
    list_display = ("sifra", "naziv", "aktiven")
    list_display_links = ("sifra", "naziv")
    list_filter = ("aktiven",)
    search_fields = ("naziv", "=sifra")
    ordering = ("sifra",)
    list_per_page = 200

    def get_readonly_fields(self, request, obj=None):
        # The code is the primary key: changing it would create a new row and
        # orphan every sheet that uses the old code. New codes are added instead.
        return ("sifra",) if obj is not None else ()


for _model in CODEBOOK_MODELS:
    admin.site.register(_model, CodebookAdmin)
