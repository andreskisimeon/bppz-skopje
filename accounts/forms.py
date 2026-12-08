from django import forms


class TokenForm(forms.Form):
    token = forms.CharField(
        label="Код од апликацијата",
        max_length=7,  # "123 456" as the phone app shows it
        widget=forms.TextInput(
            attrs={
                "autocomplete": "one-time-code",
                "inputmode": "numeric",
                "pattern": "[0-9 ]{6,7}",
                "autofocus": True,
                "class": "input text-center tracking-[0.4em] text-lg",
            }
        ),
    )

    def clean_token(self):
        token = self.cleaned_data["token"].replace(" ", "")
        if not (token.isdigit() and len(token) == 6):
            raise forms.ValidationError("Кодот има 6 цифри.")
        return token
