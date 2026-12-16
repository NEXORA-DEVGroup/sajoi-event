# Formulaires de tableau_de_bord
from django import forms

from applications.personnalisation.models import DemandeDecoration

MODES_PAIEMENT = [("Mobile Money", "Mobile Money"), ("Espèces", "Espèces"), ("Virement", "Virement"), ("Autre", "Autre")]


class PaiementEcheanceForm(forms.Form):
    mode = forms.ChoiceField(label="Mode de paiement", choices=MODES_PAIEMENT)
    reference = forms.CharField(label="Référence (facultatif)", max_length=120, required=False)


class SuiviDecorationForm(forms.ModelForm):
    prevenir_client = forms.BooleanField(
        label="Envoyer le devis par email au client", required=False,
        help_text="L'email part avec le montant ci-dessus et la demande passe à « Devis envoyé ».",
    )

    class Meta:
        model = DemandeDecoration
        fields = ["statut", "devis_montant", "note_interne"]
        labels = {"statut": "Statut", "devis_montant": "Montant du devis", "note_interne": "Note interne (non visible du client)"}
        widgets = {"note_interne": forms.Textarea(attrs={"rows": 3})}

    def clean(self):
        donnees = super().clean()
        if donnees.get("prevenir_client"):
            if not donnees.get("devis_montant"):
                self.add_error("devis_montant", "Indiquez le montant du devis avant de l'envoyer.")
            elif not self.instance.email:
                self.add_error("prevenir_client", "Le client n'a pas laissé d'adresse email.")
        return donnees