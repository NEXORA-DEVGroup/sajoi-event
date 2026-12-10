from django import forms

from applications.noyau.models import SecteurLivraison, Ville
from applications.noyau.templatetags.contexte_site import SYMBOLES


class SelectAvecVille(forms.Select):
    """Un menu déroulant dont chaque quartier garde sa ville (utilisé pour filtrer la liste)."""

    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex, attrs)
        instance = getattr(value, "instance", None)
        if instance is not None:
            option["attrs"]["data-ville"] = instance.ville_id
        return option


class SecteurChoiceField(forms.ModelChoiceField):
    def __init__(self, *args, devise="", **kwargs):
        self.symbole = SYMBOLES.get(devise, devise)
        super().__init__(*args, **kwargs)

    def label_from_instance(self, secteur):
        return f"{secteur.nom} ({secteur.ville.nom}) : livraison {secteur.tarif.frais:.0f} {self.symbole}"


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
        self.fields["secteur"] = SecteurChoiceField(
            label="Quartier de livraison", required=False, devise=pays.zone_tarifaire.devise,
            queryset=SecteurLivraison.objects.filter(
                actif=True, ville__pays=pays, ville__active=True
            ).select_related("ville", "tarif"),
            empty_label="Choisissez votre quartier", widget=SelectAvecVille,
        )
        # le quartier se place juste après la ville
        ordre = list(self.fields)
        ordre.remove("secteur")
        ordre.insert(ordre.index("ville") + 1, "secteur")
        self.order_fields(ordre)

    def clean(self):
        donnees = super().clean()
        ville, secteur = donnees.get("ville"), donnees.get("secteur")
        if ville is not None:
            if ville.secteurs.filter(actif=True).exists():
                if secteur is None:
                    self.add_error("secteur", "Choisissez le quartier de livraison.")
                elif secteur.ville_id != ville.pk:
                    self.add_error("secteur", "Ce quartier n'appartient pas à la ville choisie.")
            else:
                donnees["secteur"] = None
        return donnees


class SuiviForm(forms.Form):
    numero = forms.CharField(label="Numéro de commande", max_length=20)
    contact = forms.CharField(label="Email ou téléphone utilisé pour la commande", max_length=120)