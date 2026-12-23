from django import forms
from django.utils import timezone

from codebooks.models import Opstina
from core.sheetforms import DT_FORMAT, DT_INPUT_FORMATS, LocalDateTimeField
from smeni.models import Smena

from .models import LAT_MAX, LAT_MIN, LNG_MAX, LNG_MIN, AktivenPozar

# Rough centre of each municipality (lat, lng): the form suggests the nearest one for a new point.
# shortcut: nearest centre, not real borders; wrong near a border, so the field stays editable.
CENTRES = {
    1: (41.982, 21.470), 2: (42.033, 21.447), 3: (42.012, 21.487), 4: (42.012, 21.355), 5: (42.003, 21.395),
    6: (41.966, 21.437), 7: (41.996, 21.300), 8: (41.993, 21.428), 9: (42.007, 21.442), 10: (42.040, 21.425),
    11: (42.027, 21.565), 12: (41.885, 21.587), 13: (41.995, 21.578), 14: (41.939, 21.615), 15: (41.942, 21.410),
    16: (41.917, 21.530), 17: (42.100, 21.383),
}
FUTURE_SLACK = timezone.timedelta(minutes=5)


def dt_widget():
    return forms.DateTimeInput(attrs={"class": "input", "inputmode": "numeric", "data-datetime": "",
                                      "placeholder": "дд.мм.гггг чч:мм", "autocomplete": "off"}, format=DT_FORMAT)


class CoordinateField(forms.DecimalField):
    """Also as copied from other maps: a decimal comma, more than six decimals."""

    def to_python(self, value):
        if isinstance(value, str):
            value = value.strip().replace(",", ".")
        value = super().to_python(value)
        return value if value is None or not value.is_finite() or abs(value) > 180 else round(value, 6)


class AktivenPozarForm(forms.ModelForm):
    loaded_version = forms.CharField(widget=forms.HiddenInput, required=False, label="")  # as P-1: refuse a stale save

    class Meta:
        model = AktivenPozar
        fields = ["opis", "vid", "adresa", "opstina", "lat", "lng", "prijaven", "lokaliziran", "likvidiran",
                  "smena", "pozarnikari", "vozila", "rakovodi"]
        field_classes = {"prijaven": LocalDateTimeField, "lokaliziran": LocalDateTimeField,
                         "likvidiran": LocalDateTimeField, "lat": CoordinateField, "lng": CoordinateField}
        widgets = {
            "opis": forms.Textarea(attrs={"rows": 3, "placeholder": "Што гори, колку е голем пожарот, опасности"}),
            "vid": forms.RadioSelect,
            "lat": forms.TextInput(attrs={"inputmode": "decimal", "data-lat": ""}),
            "lng": forms.TextInput(attrs={"inputmode": "decimal", "data-lng": ""}),
            "adresa": forms.TextInput(attrs={"placeholder": "улица и број, населба или место: пинот оди таму",
                                             "autocomplete": "off"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("prijaven", "lokaliziran", "likvidiran"):
            self.fields[name].widget = dt_widget()
            self.fields[name].input_formats = DT_INPUT_FORMATS
        self.fields["opstina"].queryset = Opstina.objects.filter(sifra__in=CENTRES).order_by("naziv")
        self.fields["opstina"].empty_label = "— (избери)"
        self.fields["opstina"].label_from_instance = lambda o: o.naziv
        self.fields["opstina"].widget.attrs["data-opstina"] = ""
        self.fields["smena"].queryset = Smena.objects.all()
        self.fields["smena"].empty_label = "—"
        self.fields["pozarnikari"].widget.attrs.update({"inputmode": "numeric", "min": "0"})
        self.fields["vozila"].widget = forms.Textarea(attrs={"class": "input", "rows": 3,
                                                             "placeholder": "Едно возило во ред, на пр. Стара 3та"})
        self.fields["vozila"].help_text = ""
        for name, f in self.fields.items():
            if name != "vid":
                f.widget.attrs.setdefault("class", "input")
            f.label = f.label[:1].upper() + f.label[1:]
        self.fields["lat"].label = "Ширина"
        self.fields["lng"].label = "Должина"
        self.fields["opis"].required = True
        if self.instance.pk:
            self.fields["loaded_version"].initial = self.instance.updated_at.isoformat()

    def clean(self):
        cleaned = super().clean()
        lat, lng = cleaned.get("lat"), cleaned.get("lng")
        if lat is None or lng is None:
            self.add_error(None, "Означете го местото на картата.")
        elif not (LAT_MIN <= lat <= LAT_MAX and LNG_MIN <= lng <= LNG_MAX):
            self.add_error(None, "Точката е надвор од подрачјето на Скопје. Кликнете на местото на пожарот.")
        prijaven, lok, lik = cleaned.get("prijaven"), cleaned.get("lokaliziran"), cleaned.get("likvidiran")
        latest = timezone.now() + FUTURE_SLACK
        for name, value in (("prijaven", prijaven), ("lokaliziran", lok), ("likvidiran", lik)):
            if value and value > latest:
                self.add_error(name, "Времето не може да е во иднина.")
        if prijaven and lok and lok < prijaven:
            self.add_error("lokaliziran", "Не може пред пријавата.")
        if prijaven and lik and lik < prijaven:
            self.add_error("likvidiran", "Не може пред пријавата.")
        if lok and lik and lik < lok:
            self.add_error("likvidiran", "Не може пред локализирањето.")
        return cleaned
