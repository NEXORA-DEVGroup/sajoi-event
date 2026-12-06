# Formulaires de commandes
from django import forms

from applications.noyau.models import Ville


class CommandeForm(forms.Form):
    nom_client = forms.CharField(label="Nom complet", max_length=120)
    telephone = forms.CharField(label="Téléphone", max_length=30)
    email = forms.EmailField(label="Email (pour les confirmations)", required=False)
    ville = forms.ModelChoiceField(label="Ville de livraison", queryset=Ville.objects.none(), empty_label=None)
    adresse_livraison = forms.CharField(label="Adresse de livraison", widget=forms.Textarea(attrs={"rows": 3}))
    date_evenement = forms.DateField(
        label="Date de l'événement", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    mode_paiement = forms.ChoiceField(label="Mode de paiement", choices=[])
    note = forms.CharField(label="Précisions", required=False, widget=forms.Textarea(attrs={"rows": 2}))

    def __init__(self, *args, pays, moyens, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["ville"].queryset = Ville.objects.filter(pays=pays, active=True)
        self.fields["mode_paiement"].choices = [(m.code, m.get_code_display()) for m in moyens]


class SuiviForm(forms.Form):
    numero = forms.CharField(label="Numéro de commande", max_length=20)
    contact = forms.CharField(label="Email ou téléphone utilisé pour la commande", max_length=120)