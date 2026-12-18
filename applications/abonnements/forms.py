# Formulaires de abonnements
from django import forms

from applications.noyau.models import Pays

from .models import Abonnement


class SouscriptionForm(forms.Form):
    pays_service = forms.ModelChoiceField(
        label="Pays où seront livrées les surprises", queryset=Pays.objects.none(), empty_label=None,
        help_text="Le prix de l'abonnement dépend de ce pays.",
    )
    type_abonne = forms.ChoiceField(label="Type d'abonné", choices=Abonnement.Type.choices, initial=Abonnement.Type.SIMPLE)
    rythme = forms.ChoiceField(label="Rythme de paiement", choices=Abonnement.Rythme.choices, initial=Abonnement.Rythme.ANNUEL)
    nom_beneficiaire = forms.CharField(
        label="Nom de la personne qui recevra les surprises (facultatif)", max_length=120, required=False
    )
    personne_supplementaire = forms.CharField(
        label="Personne supplémentaire incluse (facultatif)", max_length=120, required=False,
        help_text="Nom de la personne que vous souhaitez inclure dans votre formule.",
    )
    accepte = forms.BooleanField(
        label="J'accepte les conditions de l'abonnement : la cotisation est payée à chaque échéance, "
              "et un paiement en retard peut suspendre les services."
    )

    def __init__(self, *args, programme_partenaire_actif=False, formule=None, **kwargs):
        super().__init__(*args, **kwargs)
        if formule is None or not formule.personne_supplementaire_possible:
            del self.fields["personne_supplementaire"]
        self.fields["pays_service"].queryset = Pays.objects.filter(actif=True)
        if not programme_partenaire_actif:
            self.fields["type_abonne"].choices = [(Abonnement.Type.SIMPLE, Abonnement.Type.SIMPLE.label)]
            self.fields["type_abonne"].widget = forms.HiddenInput()
        else:
            self.fields["type_abonne"].help_text = "Le client partenaire paie chaque mois et construit un droit d'accès à l'actionnariat."