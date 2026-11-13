from django import forms


class TokenForm(forms.Form):
    token = forms.CharField(
        label="Код од апликацијата",
        min_length=6,
        max_length=6,
        widget=forms.TextInput(
            attrs={
                "autocomplete": "one-time-code",
                "inputmode": "numeric",
                "pattern": "[0-9]{6}",
                "autofocus": True,
                "class": "input text-center tracking-[0.4em] text-lg",
            }
        ),
    )

    def clean_token(self):
        token = self.cleaned_data["token"].replace(" ", "")
        if not token.isdigit():
            raise forms.ValidationError("Кодот има 6 цифри.")
        return token
