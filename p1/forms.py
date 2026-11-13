from django import forms
from django.db.models import Q
from django.forms.models import BaseInlineFormSet, inlineformset_factory

from codebooks.models import Codebook, TipUcesnik

from .layout import HEADER_FIELDS, TABS
from .models import TIME_ORDER, TIME_ORDER_MESSAGE, Pozar, PozarUcesnik

RADIO_MAX = 6  # codebooks this small are shown as radio buttons, like the paper
DT_FORMAT = "%Y-%m-%dT%H:%M"

FORM_FIELDS = HEADER_FIELDS + [f for _, _, sections in TABS for _, fields in sections for f in fields]

# Narrow inputs for numbers.
NUMBER_ATTRS = {"class": "input w-40", "inputmode": "decimal"}


def codebook_queryset(model, current_pk=None):
    """Active codes, plus the code already stored on this sheet even if it was deactivated since."""
    q = Q(aktiven=True)
    if current_pk is not None:
        q |= Q(pk=current_pk)
    return model.objects.filter(q).order_by("sifra")


class CodeChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.sifra:02d} {obj.naziv}"


class CodeMultipleChoiceField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.sifra:02d} {obj.naziv}"


class PozarForm(forms.ModelForm):
    loaded_version = forms.CharField(widget=forms.HiddenInput, required=False)

    class Meta:
        model = Pozar
        fields = FORM_FIELDS
        widgets = {
            "ostetena_oprema": forms.Textarea(attrs={"rows": 3, "class": "input"}),
            "napomena": forms.Textarea(attrs={"rows": 3, "class": "input"}),
            "datum_na_listot": forms.DateInput(attrs={"type": "date", "class": "input w-48"}, format="%Y-%m-%d"),
        }

    def __init__(self, *args, read_only=False, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in list(self.fields.items()):
            model_field = Pozar._meta.get_field(name) if name != "loaded_version" else None
            if model_field is None:
                continue
            label = model_field.verbose_name
            field.label = label[:1].upper() + label[1:]
            if model_field.many_to_many:
                current = list(self.instance.teskotii.values_list("pk", flat=True)) if self.instance.pk else []
                qs = model_field.related_model.objects.filter(Q(aktiven=True) | Q(pk__in=current)).order_by("sifra")
                self.fields[name] = CodeMultipleChoiceField(
                    qs, required=False, label=field.label, widget=forms.CheckboxSelectMultiple
                )
            elif model_field.is_relation and issubclass(model_field.related_model, Codebook):
                current = getattr(self.instance, model_field.attname, None)
                qs = codebook_queryset(model_field.related_model, current)
                small = qs.count() <= RADIO_MAX
                self.fields[name] = CodeChoiceField(
                    qs,
                    required=False,
                    label=field.label,
                    empty_label="— (не е пополнето)",
                    widget=forms.RadioSelect if small else forms.Select(attrs={"class": "input"}),
                )
                if small:
                    self.fields[name].empty_label = None
            elif model_field.get_internal_type() == "DateTimeField":
                field.widget = forms.DateTimeInput(attrs={"type": "datetime-local", "class": "input w-60"}, format=DT_FORMAT)
                field.input_formats = [DT_FORMAT, "%Y-%m-%d %H:%M", "%d.%m.%Y %H:%M"]
            elif model_field.get_internal_type() in ("DecimalField", "PositiveIntegerField", "PositiveSmallIntegerField"):
                field.widget.attrs.update(NUMBER_ATTRS)
                field.widget.attrs["min"] = "0"
            elif isinstance(field.widget, forms.TextInput):
                field.widget.attrs.setdefault("class", "input")
        self.fields["reden_broj"].widget.attrs.update({"class": "input w-28"})
        self.fields["godina"].widget.attrs.update({"class": "input w-28"})
        if self.instance.pk:
            self.fields["loaded_version"].initial = self.instance.updated_at.isoformat()
        if read_only:
            for field in self.fields.values():
                field.disabled = True

    def clean(self):
        cleaned = super().clean()
        # Section 7: mark the field that breaks the order (the DB constraint is the backstop).
        nastanal, prijava = cleaned.get("pozar_nastanal"), cleaned.get("prijava_primena")
        if nastanal and prijava and prijava < nastanal:
            self.add_error("prijava_primena", "Пожарот не може да настане по примената пријава (дел 7).")
        previous = None
        for name in TIME_ORDER:
            value = cleaned.get(name)
            if value is None:
                continue
            if previous is not None and value < previous[1]:
                label = self.fields[previous[0]].label.lower()
                self.add_error(name, f"Не може да е пред „{label}“. {TIME_ORDER_MESSAGE}")
                break
            previous = (name, value)
        # 10.V / 10.VI: the area is only meaningful when the answer is "Да" (1).
        for flag, area in (("sirenje_vo_sektor", "sirenje_vo_sektor_m2"), ("prosiren_nov_sektor", "prosiren_nov_sektor_m2")):
            if cleaned.get(area) and (cleaned.get(flag) is None or cleaned[flag].sifra != 1):
                self.add_error(area, "Внесете површина само кога одговорот е „Да“.")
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


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"accept": ".pdf,.jpg,.jpeg,.png,.tif,.tiff"}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        files = data if isinstance(data, (list, tuple)) else [data]
        files = [f for f in files if f]
        if not files:
            raise forms.ValidationError("Изберете барем една датотека.")
        return [super(MultipleFileField, self).clean(f, initial) for f in files]


class DokumentUploadForm(forms.Form):
    datoteki = MultipleFileField(label="Датотеки")
    tip = CodeChoiceField(queryset=None, label="Вид", required=True)
    opis = forms.CharField(label="Опис", max_length=255, required=False, widget=forms.TextInput(attrs={"class": "input"}))

    def __init__(self, *args, default_tip=None, **kwargs):
        from codebooks.models import TipDokument

        super().__init__(*args, **kwargs)
        self.fields["tip"].queryset = codebook_queryset(TipDokument)
        self.fields["tip"].widget.attrs["class"] = "input"
        if default_tip:
            self.fields["tip"].initial = default_tip
