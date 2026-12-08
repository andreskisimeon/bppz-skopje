"""Field setup shared by the P-1 and P-2 sheet forms."""

from datetime import datetime, timezone as dt_timezone

from django import forms
from django.db.models import Q
from django.utils import timezone

from codebooks.models import Codebook

RADIO_MAX = 6  # codebooks this small are shown as radio buttons, like the paper
# Dates and times are shown and typed the Macedonian way, 14.01.2026 21:05, whatever the browser's language
# (the browser's own pickers showed mm/dd/yyyy on English systems). ISO forms are still accepted.
DT_FORMAT = "%d.%m.%Y %H:%M"
DT_INPUT_FORMATS = [DT_FORMAT, "%d.%m.%Y %H.%M", "%d.%m.%Y %H%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]
D_FORMAT = "%d.%m.%Y"
D_INPUT_FORMATS = [D_FORMAT, "%Y-%m-%d"]
NUMBER_ATTRS = {"class": "input w-40", "inputmode": "decimal"}


class LocalDateTimeField(forms.DateTimeField):
    """Also accepts the repeated hour of the autumn clock change (25.10.2026 02:30 exists twice), taking its first
    occurrence; Django refuses it, so such a fire could not be entered. A time skipped in spring is still refused."""

    def to_python(self, value):
        if isinstance(value, str) and value.strip():
            for fmt in self.input_formats:
                try:
                    naive = datetime.strptime(value.strip(), fmt)
                except ValueError:
                    continue
                aware = timezone.make_aware(naive)  # zoneinfo: first occurrence of a repeated hour
                if aware.astimezone(dt_timezone.utc).astimezone(aware.tzinfo).replace(tzinfo=None) == naive:
                    return aware
                break  # skipped hour: Django's own error below
        return super().to_python(value)


def codebook_queryset(model, current_pk=None):
    """Active codes, plus the code already stored on this sheet even if it was deactivated since."""
    q = Q(aktiven=True)
    if current_pk is not None:
        q |= Q(pk=current_pk)
    return model.objects.filter(q).order_by("sifra")


class LoadedChoiceIterator(forms.models.ModelChoiceIterator):
    """Choices from rows already loaded for this form, instead of a COUNT plus a cursor query per render."""

    def __iter__(self):
        if self.field.empty_label is not None:
            yield ("", self.field.empty_label)
        for obj in self.field.rows:
            yield self.choice(obj)

    def __len__(self):
        return len(self.field.rows) + (self.field.empty_label is not None)

    def __bool__(self):
        return self.field.empty_label is not None or bool(self.field.rows)


class CodeChoiceField(forms.ModelChoiceField):
    def __init__(self, queryset, *args, rows=None, **kwargs):
        if rows is not None:  # choices already loaded by setup_sheet_fields
            self.rows = rows
            self.iterator = LoadedChoiceIterator
        super().__init__(queryset, *args, **kwargs)

    def label_from_instance(self, obj):
        return f"{obj.sifra:02d} {obj.naziv}"


class CodeMultipleChoiceField(forms.ModelMultipleChoiceField):
    def __init__(self, queryset, *args, rows=None, **kwargs):
        if rows is not None:  # choices already loaded by setup_sheet_fields
            self.rows = rows
            self.iterator = LoadedChoiceIterator
        super().__init__(queryset, *args, **kwargs)

    def label_from_instance(self, obj):
        return f"{obj.sifra:02d} {obj.naziv}"


def setup_sheet_fields(form, model, read_only=False):
    """Labels, codebook widgets (radio for small lists), date/number inputs, read-only mode."""
    active_rows = {}  # codebook model -> active rows; several fields share one codebook (e.g. Да / Не)

    def rows_for(model, extra_pks):
        if model not in active_rows:
            active_rows[model] = list(model.objects.filter(aktiven=True).order_by("sifra"))
        rows = active_rows[model]
        missing = [pk for pk in extra_pks if pk is not None and pk not in {r.pk for r in rows}]
        if missing:  # a code stored on this sheet that was deactivated since
            rows = sorted(rows + list(model.objects.filter(pk__in=missing)), key=lambda r: r.sifra)
        return rows

    for name, field in list(form.fields.items()):
        try:
            model_field = model._meta.get_field(name)
        except Exception:
            continue
        label = str(model_field.verbose_name)
        field.label = label[:1].upper() + label[1:]
        if model_field.many_to_many:
            current = list(getattr(form.instance, name).values_list("pk", flat=True)) if form.instance.pk else []
            qs = model_field.related_model.objects.filter(Q(aktiven=True) | Q(pk__in=current)).order_by("sifra")
            form.fields[name] = CodeMultipleChoiceField(
                qs, rows=rows_for(model_field.related_model, current), required=False, label=field.label,
                widget=forms.CheckboxSelectMultiple,
            )
        elif model_field.is_relation and issubclass(model_field.related_model, Codebook):
            current_pk = getattr(form.instance, model_field.attname, None)
            qs = codebook_queryset(model_field.related_model, current_pk)
            rows = rows_for(model_field.related_model, [current_pk])
            small = len(rows) <= RADIO_MAX
            form.fields[name] = CodeChoiceField(
                qs, rows=rows, required=False, label=field.label, empty_label=None if small else "— (не е пополнето)",
                widget=forms.RadioSelect if small else forms.Select(attrs={"class": "input"}),
            )
        elif model_field.get_internal_type() == "DateTimeField":
            field.widget = forms.DateTimeInput(attrs={"class": "input w-48", "inputmode": "numeric", "data-datetime": "",
                                                      "placeholder": "дд.мм.гггг чч:мм", "autocomplete": "off"},
                                               format=DT_FORMAT)
            field.input_formats = DT_INPUT_FORMATS
            field.__class__ = LocalDateTimeField  # same field, only the parsing above differs
        elif model_field.get_internal_type() == "DateField":
            field.widget = forms.DateInput(attrs={"class": "input w-40", "inputmode": "numeric", "data-date": "",
                                                  "placeholder": "дд.мм.гггг", "autocomplete": "off"}, format=D_FORMAT)
            field.input_formats = D_INPUT_FORMATS
        elif model_field.get_internal_type() in ("DecimalField", "PositiveIntegerField", "PositiveSmallIntegerField", "IntegerField"):
            field.widget.attrs.update(NUMBER_ATTRS)
            if not (model_field.name == "max_temperatura"):
                field.widget.attrs["min"] = "0"
        elif isinstance(field.widget, forms.Textarea):
            field.widget.attrs.update({"rows": 3, "class": "input"})
        elif isinstance(field.widget, forms.TextInput):
            field.widget.attrs.setdefault("class", "input")
    # Number and year are typed in the page title: "Лист П-1 бр. [3] / [2026]".
    for name, css, label in (("reden_broj", "title-input title-number", "Реден број на листот"),
                             ("godina", "title-input title-year", "Година")):
        if name in form.fields:
            form.fields[name].widget.attrs.update({"class": css, "aria-label": label, "inputmode": "numeric"})
    if "loaded_version" in form.fields and form.instance.pk:
        form.fields["loaded_version"].initial = form.instance.updated_at.isoformat()
    if read_only:
        for field in form.fields.values():
            field.disabled = True


def check_order(form, names, message):
    """Mark the first field whose time is earlier than the previous filled-in one."""
    previous = None
    for name in names:
        value = form.cleaned_data.get(name)
        if value is None:
            continue
        if previous is not None and value < previous[1]:
            label = form.fields[previous[0]].label.lower()
            form.add_error(name, f"Не може да е пред „{label}“. {message}")
            return
        previous = (name, value)
