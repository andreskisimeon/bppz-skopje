from django import forms
from django.forms.models import BaseInlineFormSet, inlineformset_factory

from codebooks.models import TipUcesnik
from core.completeness import grid_has_values, mark, optional_fields
from core.sheetforms import check_order, setup_sheet_fields

from .completeness import RULES
from .layout import HEADER_FIELDS, TABS, tab_of_field
from .models import TIME_ORDER, TIME_ORDER_MESSAGE, Pozar, PozarUcesnik

FORM_FIELDS = HEADER_FIELDS + [f for _, _, sections in TABS for _, fields in sections for f in fields]


class PozarForm(forms.ModelForm):
    loaded_version = forms.CharField(widget=forms.HiddenInput, required=False)

    class Meta:
        model = Pozar
        fields = FORM_FIELDS
        widgets = {"ostetena_oprema": forms.Textarea, "napomena": forms.Textarea}

    def __init__(self, *args, read_only=False, **kwargs):
        super().__init__(*args, **kwargs)
        setup_sheet_fields(self, Pozar, read_only)
        self.optional_fields = optional_fields(self, RULES)
        if self.instance.pk and self.instance.dokumenti.exists():
            # Scans are stored in a <year>/<number>/ folder: the number and year stay fixed once a scan is attached.
            for name in ("reden_broj", "godina"):
                self.fields[name].disabled = True

    def clean(self):
        cleaned = super().clean()
        # Section 7: mark the field that breaks the order (the DB constraint is the backstop).
        nastanal, prijava = cleaned.get("pozar_nastanal"), cleaned.get("prijava_primena")
        if nastanal and prijava and prijava < nastanal:
            self.add_error("prijava_primena", "Пожарот не може да настане по примената пријава (дел 7).")
        check_order(self, TIME_ORDER, TIME_ORDER_MESSAGE)
        # 10.V / 10.VI: the area is only meaningful when the answer is "Да" (1).
        for flag, area in (("sirenje_vo_sektor", "sirenje_vo_sektor_m2"), ("prosiren_nov_sektor", "prosiren_nov_sektor_m2")):
            if cleaned.get(area) and (cleaned.get(flag) is None or cleaned[flag].sifra != 1):
                self.add_error(area, "Внесете површина само кога одговорот е „Да“.")
        # Everything that applies must be filled (core/completeness.py); the list is shown above the form.
        self.missing_required = mark(self, RULES, tab_of_field())
        return cleaned


class UcesnikForm(forms.ModelForm):
    class Meta:
        model = PozarUcesnik
        fields = ["tip_ucesnik", "broj_pp_vozila", "broj_ucesnici", "broj_rabotni_casovi"]
        widgets = {
            "tip_ucesnik": forms.HiddenInput,
            "broj_pp_vozila": forms.NumberInput(attrs={"class": "input w-24", "min": "0"}),
            "broj_ucesnici": forms.NumberInput(attrs={"class": "input w-24", "min": "0"}),
            "broj_rabotni_casovi": forms.NumberInput(attrs={"class": "input w-28", "min": "0", "step": "0.5"}),
        }

    def __init__(self, *args, read_only=False, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            # The row's participant type is fixed; only the numbers can change.
            self.fields["tip_ucesnik"].disabled = True
        if read_only:
            for f in self.fields.values():
                f.disabled = True

    @property
    def tip(self):
        if self.instance.pk:
            return self.instance.tip_ucesnik
        return self.initial.get("tip_ucesnik")


class BaseUcesnikFormSet(BaseInlineFormSet):
    def __init__(self, *args, read_only=False, **kwargs):
        self.read_only = read_only
        super().__init__(*args, **kwargs)

    def get_form_kwargs(self, index):
        kwargs = super().get_form_kwargs(index)
        kwargs["read_only"] = self.read_only
        return kwargs

    def clean(self):
        super().clean()
        tips = [f.cleaned_data.get("tip_ucesnik") for f in self.forms if hasattr(f, "cleaned_data")]
        tips = [t.pk for t in tips if t is not None]
        if len(tips) != len(set(tips)):
            raise forms.ValidationError("Секој вид учесник може да се внесе само еднаш.")
        self.missing_required = []
        if not self.read_only and not grid_has_values(self, ["broj_pp_vozila", "broj_ucesnici", "broj_rabotni_casovi"]):
            self.missing_required = [("барем еден ред", "t5")]
            raise forms.ValidationError("Внесете барем еден ред: кои учествувале во интервенцијата.")


def ucesnik_formset(instance, data=None, read_only=False):
    """Fixed rows: existing rows when editing; one row per participant type for a new sheet."""
    if instance.pk:
        rows = instance.ucesnici.count()
        factory = inlineformset_factory(
            Pozar, PozarUcesnik, form=UcesnikForm, formset=BaseUcesnikFormSet,
            extra=0, can_delete=False, max_num=rows, validate_max=True,
        )
        return factory(data, instance=instance, prefix="uc", read_only=read_only,
                       queryset=instance.ucesnici.select_related("tip_ucesnik"))
    tips = list(TipUcesnik.objects.filter(aktiven=True).order_by("sifra"))
    factory = inlineformset_factory(
        Pozar, PozarUcesnik, form=UcesnikForm, formset=BaseUcesnikFormSet,
        extra=len(tips), can_delete=False, max_num=len(tips), validate_max=True,
    )
    return factory(data, instance=instance, prefix="uc", read_only=read_only,
                   queryset=PozarUcesnik.objects.none(), initial=[{"tip_ucesnik": t} for t in tips])
