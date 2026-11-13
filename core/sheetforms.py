"""Field setup shared by the P-1 and P-2 sheet forms."""

from django import forms
from django.db.models import Q

from codebooks.models import Codebook

RADIO_MAX = 6  # codebooks this small are shown as radio buttons, like the paper
DT_FORMAT = "%Y-%m-%dT%H:%M"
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


def setup_sheet_fields(form, model, read_only=False):
    """Labels, codebook widgets (radio for small lists), date/number inputs, read-only mode."""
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
            form.fields[name] = CodeMultipleChoiceField(qs, required=False, label=field.label, widget=forms.CheckboxSelectMultiple)
        elif model_field.is_relation and issubclass(model_field.related_model, Codebook):
            qs = codebook_queryset(model_field.related_model, getattr(form.instance, model_field.attname, None))
            small = qs.count() <= RADIO_MAX
            form.fields[name] = CodeChoiceField(
                qs, required=False, label=field.label, empty_label=None if small else "— (не е пополнето)",
                widget=forms.RadioSelect if small else forms.Select(attrs={"class": "input"}),
            )
        elif model_field.get_internal_type() == "DateTimeField":
            field.widget = forms.DateTimeInput(attrs={"type": "datetime-local", "class": "input w-60"}, format=DT_FORMAT)
            field.input_formats = [DT_FORMAT, "%Y-%m-%d %H:%M", "%d.%m.%Y %H:%M"]
        elif model_field.get_internal_type() == "DateField":
            field.widget = forms.DateInput(attrs={"type": "date", "class": "input w-48"}, format="%Y-%m-%d")
        elif model_field.get_internal_type() in ("DecimalField", "PositiveIntegerField", "PositiveSmallIntegerField", "IntegerField"):
            field.widget.attrs.update(NUMBER_ATTRS)
            if not (model_field.name == "max_temperatura"):
                field.widget.attrs["min"] = "0"
        elif isinstance(field.widget, forms.Textarea):
            field.widget.attrs.update({"rows": 3, "class": "input"})
        elif isinstance(field.widget, forms.TextInput):
            field.widget.attrs.setdefault("class", "input")
    for name in ("reden_broj", "godina"):
        if name in form.fields:
            form.fields[name].widget.attrs.update({"class": "input w-28"})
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
