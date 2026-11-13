from django import forms

from core.sheetforms import CodeChoiceField, codebook_queryset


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
