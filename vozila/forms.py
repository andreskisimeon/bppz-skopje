from django import forms
from django.db.models import Q
from django.utils import timezone

from aktivni.models import AktivenPozar
from core.sheetforms import (D_FORMAT, D_INPUT_FORMATS, DT_FORMAT, DT_INPUT_FORMATS, LocalDateTimeField, in_calendar,
                             typed_number)

from .models import MAX_TRIP, Izlez, Vozilo

FUTURE_SLACK = timezone.timedelta(minutes=5)


def _style(form):
    for f in form.fields.values():
        if not isinstance(f.widget, forms.CheckboxInput):
            f.widget.attrs.setdefault("class", "input")
        f.label = f.label[:1].upper() + f.label[1:]


class VoziloForm(forms.ModelForm):
    class Meta:
        model = Vozilo
        fields = ["ime", "registracija", "tip", "zabeleska", "aktivno"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)

    def clean_ime(self):
        ime = " ".join(self.cleaned_data["ime"].split())
        if "," in ime:  # on a fire a comma separates two vehicles
            raise forms.ValidationError("Името не може да има запирка.")
        return ime


class IzlezForm(forms.ModelForm):
    class Meta:
        model = Izlez
        fields = ["vozilo", "namena", "trgna", "vrati", "pozar", "smena", "vozac", "motocasovi", "km_pocetok", "km_kraj",
                  "zabeleska"]
        field_classes = {"trgna": LocalDateTimeField, "vrati": LocalDateTimeField}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("trgna", "vrati"):
            self.fields[name].widget = forms.DateTimeInput(format=DT_FORMAT, attrs={
                "class": "input", "inputmode": "numeric", "data-datetime": "", "placeholder": "дд.мм.гггг чч:мм",
                "autocomplete": "off"})
            self.fields[name].input_formats = DT_INPUT_FORMATS
        for name in ("km_pocetok", "km_kraj", "motocasovi"):
            typed_number(self.fields[name], "input")
        self.fields["vrati"].help_text = "Празно: возилото е сè уште надвор."
        self.fields["motocasovi"].help_text = "Колку часа работела пумпата, на пр. 1,5. Не е задолжително."
        self.fields["vozilo"].queryset = Vozilo.objects.filter(Q(aktivno=True) | Q(pk=self.instance.vozilo_id))
        self.fields["vozilo"].empty_label = "— (избери)"
        # The latest fires are enough to choose from; the one already linked (or asked for) stays in the list.
        recent = list(AktivenPozar.objects.values_list("pk", flat=True)[:60])
        extra = [x for x in (self.instance.pozar_id, self.initial.get("pozar"), self.data.get("pozar")) if str(x or "").isdecimal() and len(str(x)) < 10]
        self.fields["pozar"].queryset = AktivenPozar.objects.filter(pk__in=recent + [int(x) for x in extra]).select_related("opstina")
        self.fields["pozar"].empty_label = "—"
        self.fields["smena"].empty_label = "според времето на тргнување"
        _style(self)

    def clean(self):
        cleaned = super().clean()
        trgna, vrati = cleaned.get("trgna"), cleaned.get("vrati")
        latest = timezone.now() + FUTURE_SLACK
        for name, value in (("trgna", trgna), ("vrati", vrati)):
            if value and value > latest:
                self.add_error(name, "Времето не може да е во иднина.")
        if trgna and vrati and vrati < trgna:
            self.add_error("vrati", "Не може да се врати пред да тргне.")
        elif trgna and vrati and vrati - trgna > MAX_TRIP:
            self.add_error("vrati", "Излезот е подолг од 31 ден. Проверете ги датумите.")
        a, b = cleaned.get("km_pocetok"), cleaned.get("km_kraj")
        if a is not None and b is not None and b < a:
            self.add_error("km_kraj", "Помалку од километрите на тргнување.")
        if cleaned.get("pozar") and cleaned.get("namena") != Izlez.Namena.POZAR:
            self.add_error("pozar", "Пожар се избира само кога намената е „Пожар“.")
        return cleaned


class PeriodForm(forms.Form):
    """Filter of the log and the report. Empty dates: the current month."""

    od = forms.DateField(label="Од", required=False, input_formats=D_INPUT_FORMATS, validators=[in_calendar])
    do = forms.DateField(label="До", required=False, input_formats=D_INPUT_FORMATS, validators=[in_calendar])
    vozilo = forms.ModelChoiceField(Vozilo.objects.all(), label="Возило", required=False, empty_label="сите")
    namena = forms.ChoiceField(label="Намена", required=False, choices=[("", "сите")] + Izlez.Namena.choices)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("od", "do"):
            self.fields[name].widget = forms.DateInput(format=D_FORMAT, attrs={
                "inputmode": "numeric", "placeholder": "дд.мм.гггг", "data-date": "", "autocomplete": "off"})
        _style(self)

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("od") and cleaned.get("do") and cleaned["do"] < cleaned["od"]:
            self.add_error("do", "Датумот „до“ е пред „од“.")
        return cleaned
