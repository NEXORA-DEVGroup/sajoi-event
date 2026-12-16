# Formulaires de noyau
from django import forms


class FormulaireContact(forms.Form):
    nom = forms.CharField(label="Votre nom", max_length=80)
    email = forms.EmailField(label="Votre e-mail")
    sujet = forms.CharField(label="Sujet", max_length=120)
    message = forms.CharField(label="Message", max_length=3000, widget=forms.Textarea(attrs={"rows": 6}))
    # Piège à robots : champ caché que seul un robot remplit.
    site_web = forms.CharField(required=False, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}))
