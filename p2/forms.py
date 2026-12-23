from django import forms
from django.forms.models import BaseInlineFormSet, inlineformset_factory

from core.completeness import mark, optional_fields
from core.sheetforms import check_order, plain_number, setup_sheet_fields, typed_number

from .completeness import RULES
from .layout import FORM_FIELDS, tab_of_field
from .models import AIRCRAFT, DROPS_MESSAGE, GRIDS, TIME_ORDER, TIME_ORDER_MESSAGE, Pozar2


class Pozar2Form(forms.ModelForm):
    loaded_version = forms.CharField(widget=forms.HiddenInput, required=False)

    class Meta:
        model = Pozar2
        fields = FORM_FIELDS
        widgets = {"napomena": forms.Textarea}

    def __init__(self, *args, read_only=False, **kwargs):
        super().__init__(*args, **kwargs)
        setup_sheet_fields(self, Pozar2, read_only)
        # 10.1 / 10.2 are checked together with the tables (p2/completeness.check_tables).
        self.optional_fields = optional_fields(self, RULES, also_required=("pasista_sifra", "namena_suma"))
        if self.instance.pk and self.instance.dokumenti.exists():
            # Scans are stored in a <year>/<number>/ folder: the number and year stay fixed once a scan is attached.
            for name in ("reden_broj", "godina"):
                self.fields[name].disabled = True

    def clean(self):
        cleaned = super().clean()
        check_order(self, TIME_ORDER, TIME_ORDER_MESSAGE)
        od, do = cleaned.get("nadmorska_od"), cleaned.get("nadmorska_do")
        if od is not None and do is not None and do < od:
            self.add_error("nadmorska_do", "Надморска височина „до“ не може да е помала од „од“.")
        # Everything that applies must be filled (core/completeness.py); the list is shown above the form.
        self.missing_required = mark(self, RULES, tab_of_field())
        return cleaned


class GridRowForm(forms.ModelForm):
    """One row of a paper table. The row keys (codebook codes) are fixed; only the values are entered."""

    def __init__(self, *args, read_only=False, **kwargs):
        super().__init__(*args, **kwargs)
        for name in self._meta.model.KEYS:
            self.fields[name].widget = forms.HiddenInput()
            if self.instance.pk:
                self.fields[name].disabled = True
        for name, field in self.fields.items():
            if name in self._meta.model.KEYS:
                continue
            if isinstance(field.widget, forms.NumberInput):
                typed_number(field, "input input-cell")
            else:
                field.widget.attrs.update({"class": "input input-cell"})
            if read_only:
                field.disabled = True

    def row_keys(self):
        if self.instance.pk:
            return [getattr(self.instance, k) for k in self._meta.model.KEYS]
        return [self.initial.get(k) for k in self._meta.model.KEYS]


class VozilaRowForm(GridRowForm):
    def clean(self):
        cleaned = super().clean()
        vozilo = cleaned.get("vozilo") or getattr(self.instance, "vozilo", None)
        if cleaned.get("broj_isfrluvanja") == 0 and vozilo is not None and vozilo.sifra not in AIRCRAFT:
            cleaned["broj_isfrluvanja"] = None  # "0 if there are none" is right for a tractor too: it has no drops
        if cleaned.get("broj_isfrluvanja") is not None and vozilo is not None and vozilo.sifra not in AIRCRAFT:
            self.add_error("broj_isfrluvanja", f"{vozilo.naziv}: {DROPS_MESSAGE}")
        return cleaned


class BaseGridFormSet(BaseInlineFormSet):
    def __init__(self, *args, read_only=False, grid=None, **kwargs):
        self.read_only, self.grid = read_only, grid
        super().__init__(*args, **kwargs)

    def get_form_kwargs(self, index):
        return {**super().get_form_kwargs(index), "read_only": self.read_only}

    def clean(self):
        super().clean()
        seen = set()
        for f in self.forms:
            if not hasattr(f, "cleaned_data"):
                continue
            k = tuple(getattr(v, "pk", v) for v in (f.cleaned_data.get(n) for n in self.grid.keys))
            if None not in k:
                if k in seen:
                    raise forms.ValidationError("Секој ред од табелата може да се внесе само еднаш.")
                seen.add(k)

    def column_totals(self):
        """Sum per column of the values as shown (bound data or saved), for the "вкупно" row."""
        totals = {}
        for name in self.grid.totals:
            total = 0
            for f in self.forms:
                raw = f[name].value()
                try:
                    total += float(plain_number(str(raw))) if raw not in (None, "") else 0
                except ValueError:
                    pass
            totals[name] = total
        return [totals.get(n) if n in self.grid.totals else None for n in self.grid.values]


def grid_formset(grid, sheet, data=None, read_only=False):
    form_class = VozilaRowForm if grid.prefix == "g72" else GridRowForm
    fields = grid.keys + grid.values
    if sheet.pk:
        rows = grid.rows(sheet)
        factory = inlineformset_factory(
            Pozar2, grid.model, form=form_class, formset=BaseGridFormSet, fields=fields, fk_name="pozar2",
            extra=0, can_delete=False, max_num=rows.count(), validate_max=True,
        )
        return factory(data, instance=sheet, prefix=grid.prefix, queryset=rows, read_only=read_only, grid=grid)
    combos = grid.key_combinations()
    factory = inlineformset_factory(
        Pozar2, grid.model, form=form_class, formset=BaseGridFormSet, fields=fields, fk_name="pozar2",
        extra=len(combos), can_delete=False, max_num=len(combos), validate_max=True,
    )
    return factory(data, instance=sheet, prefix=grid.prefix, queryset=grid.model.objects.none(),
                   initial=combos, read_only=read_only, grid=grid)


def grid_formsets(sheet, data=None, read_only=False):
    return {g.prefix: grid_formset(g, sheet, data, read_only) for g in GRIDS}
