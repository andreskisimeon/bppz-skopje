from django import forms
from django.db.models import Q

from core.sheetforms import D_FORMAT, D_INPUT_FORMATS, in_calendar

from .models import Otsustvo, Vraboten


def staff_label(v):
    return f"{v.prezime} {v.ime} ({v.sluzben_broj or '—'}, смена {v.smena_id or '—'})"


class VrabotenForm(forms.ModelForm):
    class Meta:
        model = Vraboten
        fields = ["sluzben_broj", "ime", "prezime", "smena", "rabotno_mesto", "stanica", "telefon",
                  "veroispoved", "nacionalnost", "redosled", "aktiven"]

    field_order = ["sluzben_broj", "ime", "prezime", "smena", "smena_od"]
    smena_od = forms.DateField(
        label="во новата смена од", required=False, input_formats=D_INPUT_FORMATS, validators=[in_calendar],
        help_text="Кога се менува смената (или за да се поправи датумот на промената). Празно = од денес. "
                  "Деновите пред тоа остануваат во старата смена.",
        widget=forms.DateInput(attrs={"inputmode": "numeric", "placeholder": "дд.мм.гггг", "data-date": ""}, format=D_FORMAT))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk:
            del self.fields["smena_od"]
        for f in self.fields.values():
            if not isinstance(f.widget, forms.CheckboxInput):
                f.widget.attrs.setdefault("class", "input")
            f.label = f.label[:1].upper() + f.label[1:]

    def clean_smena_od(self):
        from django.utils import timezone

        od = self.cleaned_data.get("smena_od")
        if od and od > timezone.localdate():
            raise forms.ValidationError("Промената може да важи од денес или од минат датум.")
        return od


class OtsustvoForm(forms.ModelForm):
    class Meta:
        model = Otsustvo
        fields = ["vraboten", "vid", "od", "do", "zabeleska"]
        widgets = {
            "od": forms.DateInput(attrs={"inputmode": "numeric", "placeholder": "дд.мм.гггг", "data-date": ""}, format=D_FORMAT),
            "do": forms.DateInput(attrs={"inputmode": "numeric", "placeholder": "дд.мм.гггг", "data-date": ""}, format=D_FORMAT),
        }

    def __init__(self, *args, show_sick_note=True, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("od", "do"):
            self.fields[name].input_formats = D_INPUT_FORMATS
            self.fields[name].validators.append(in_calendar)
        # An existing absence keeps its employee even after they were set inactive, so it can still be corrected.
        self.fields["vraboten"].queryset = Vraboten.objects.filter(
            Q(aktiven=True, smena__isnull=False) | Q(pk=self.instance.vraboten_id)).select_related("smena")
        self.fields["vraboten"].label_from_instance = staff_label
        for name, f in self.fields.items():
            f.widget.attrs.setdefault("class", "input")
            f.label = f.label[:1].upper() + f.label[1:]
        self.show_sick_note = show_sick_note
        if not show_sick_note and self.instance.pk and self.instance.vid == "B":
            # Users without the permission can't read the sick-leave note, so they can't edit it either.
            self.fields["zabeleska"].disabled = True
            self.initial["zabeleska"] = "(скриено)"

    def clean(self):
        cleaned = super().clean()
        od, do = cleaned.get("od"), cleaned.get("do")
        if od and do and do < od:
            self.add_error("do", "Датумот „до“ не може да е пред „од“.")
        if od and do and (do - od).days > 366:
            self.add_error("do", "Отсуството е подолго од една година. Проверете ги датумите.")
        return cleaned

    def save(self, commit=True):
        if self.fields["zabeleska"].disabled:
            self.instance.zabeleska = Otsustvo.objects.get(pk=self.instance.pk).zabeleska
        return super().save(commit)


class ZamenaForm(forms.Form):
    prv = forms.ModelChoiceField(Vraboten.objects.none(), label="Прв вработен (кој бара замена)")
    vtor = forms.ModelChoiceField(Vraboten.objects.none(), label="Втор вработен")
    vid = forms.ChoiceField(label="Вид на замена", widget=forms.RadioSelect,
                            choices=[("den", "За еден ден: секој ја работи смената на другиот"),
                                     ("trajna", "Трајна: ги заменува смените на двајцата")], initial="den")
    datum = forms.DateField(label="Датум", input_formats=D_INPUT_FORMATS, validators=[in_calendar],
                            widget=forms.DateInput(attrs={"inputmode": "numeric", "placeholder": "дд.мм.гггг", "data-date": ""},
                                                   format=D_FORMAT))
    pricina = forms.CharField(label="Причина за замената", max_length=255, initial="Лични причини / договор меѓу работниците")

    def __init__(self, *args, shifts=(1, 2, 3, 4), **kwargs):
        super().__init__(*args, **kwargs)
        qs = Vraboten.objects.filter(aktiven=True, smena_id__in=shifts).select_related("smena").order_by("smena", "prezime", "ime")
        for name in ("prv", "vtor"):
            self.fields[name].queryset = qs
            self.fields[name].label_from_instance = staff_label
        for name, f in self.fields.items():
            if name != "vid":
                f.widget.attrs.setdefault("class", "input")
