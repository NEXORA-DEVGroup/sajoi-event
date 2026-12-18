from datetime import date

from django import forms

from applications.noyau.models import Ville

from .models import DemandeDecoration, OptionGateau

TAILLE_MAX_MODELE = 5 * 1024 * 1024  # 5 Mo


class CompositionGateauForm(forms.Form):
    nb_parts = forms.IntegerField(label="Nombre de parts", min_value=1, max_value=300, initial=10)
    nb_etages = forms.IntegerField(
        label="Nombre d'étages", min_value=1, max_value=6, initial=1,
        widget=forms.Select(choices=[(i, str(i)) for i in range(1, 7)]),
    )
    gout = forms.ModelChoiceField(label="Goût", queryset=OptionGateau.objects.none(), empty_label=None)
    garniture = forms.ModelChoiceField(
        label="Garniture", queryset=OptionGateau.objects.none(), required=False, empty_label="Aucune"
    )
    couleur = forms.ModelChoiceField(
        label="Couleur", queryset=OptionGateau.objects.none(), required=False, empty_label="Au choix de l'équipe"
    )
    nom_sur_gateau = forms.CharField(label="Nom ou message à écrire sur le gâteau", max_length=60, required=False)
    precisions = forms.CharField(label="Précisions", required=False, widget=forms.Textarea(attrs={"rows": 3}))
    modele = forms.ImageField(label="Modèle ou photo d'inspiration (facultatif)", required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        actives = OptionGateau.objects.filter(actif=True)
        self.fields["gout"].queryset = actives.filter(type=OptionGateau.Type.GOUT)
        for nom, type_ in (("garniture", OptionGateau.Type.GARNITURE), ("couleur", OptionGateau.Type.COULEUR)):
            options = actives.filter(type=type_)
            if options.exists():
                self.fields[nom].queryset = options
            else:
                del self.fields[nom]  # rien à proposer : le champ n'apparaît pas

    def clean_modele(self):
        fichier = self.cleaned_data.get("modele")
        if fichier and fichier.size > TAILLE_MAX_MODELE:
            raise forms.ValidationError("L'image est trop lourde (5 Mo maximum).")
        return fichier

    def options_choisies(self):
        d = self.cleaned_data
        return [o for o in (d.get("gout"), d.get("garniture"), d.get("couleur")) if o]


# --- Demande de décoration ---

MAX_PHOTOS = 5


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    """Plusieurs images dans un seul champ."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"accept": "image/*"}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        if not data:
            return []
        fichiers = data if isinstance(data, (list, tuple)) else [data]
        propres = [super(MultipleImageField, self).clean(f, initial) for f in fichiers]
        return [f for f in propres if f]


class DemandeDecorationForm(forms.ModelForm):
    photos = MultipleImageField(label=f"Photos de l'espace (jusqu'à {MAX_PHOTOS})", required=False)

    class Meta:
        model = DemandeDecoration
        fields = [
            "nom_client", "telephone", "email", "type_evenement", "date_evenement", "ville",
            "adresse_lieu", "longueur_m", "largeur_m", "hauteur_m", "style", "couleurs",
            "budget_indicatif", "idees",
        ]
        labels = {
            "nom_client": "Nom complet", "telephone": "Téléphone",
            "email": "Email (pour la réponse)", "type_evenement": "Type d'événement",
            "date_evenement": "Date de l'événement", "ville": "Ville", "adresse_lieu": "Adresse du lieu",
            "longueur_m": "Longueur (m)", "largeur_m": "Largeur (m)", "hauteur_m": "Hauteur (m)",
            "style": "Style souhaité", "couleurs": "Couleurs principales",
            "budget_indicatif": "Budget indicatif", "idees": "Vos idées et inspirations",
        }
        widgets = {
            "date_evenement": forms.DateInput(attrs={"type": "date"}),
            "adresse_lieu": forms.Textarea(attrs={"rows": 2}),
            "idees": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, pays, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["ville"].queryset = Ville.objects.filter(pays=pays, active=True)
        self.fields["ville"].empty_label = None
        if "style" in self.fields:
            self.fields["style"].required = False
        devise = pays.zone_tarifaire.devise
        self.fields["budget_indicatif"].label = f"Budget indicatif ({devise})"

    def clean_date_evenement(self):
        jour = self.cleaned_data["date_evenement"]
        if jour < date.today():
            raise forms.ValidationError("La date de l'événement doit être à venir.")
        return jour

    def clean_photos(self):
        photos = self.cleaned_data.get("photos", [])
        if len(photos) > MAX_PHOTOS:
            raise forms.ValidationError(f"{MAX_PHOTOS} photos au maximum.")
        for photo in photos:
            if photo.size > TAILLE_MAX_MODELE:
                raise forms.ValidationError("Une photo est trop lourde (5 Mo maximum).")
        return photos


class DemandeSurpriseForm(DemandeDecorationForm):
    """Une surprise sur mesure : pour qui, quelle occasion, où et quand la livrer, et ce dont le client rêve."""

    photos = MultipleImageField(label=f"Photos d'inspiration (jusqu'à {MAX_PHOTOS})", required=False)

    class Meta(DemandeDecorationForm.Meta):
        fields = [
            "nom_client", "telephone", "email", "destinataire", "type_evenement", "date_evenement", "ville",
            "adresse_lieu", "couleurs", "budget_indicatif", "idees",
        ]
        labels = {
            **DemandeDecorationForm.Meta.labels,
            "destinataire": "Pour qui est la surprise ? (prénom)",
            "type_evenement": "Occasion",
            "date_evenement": "Date de livraison souhaitée",
            "adresse_lieu": "Adresse de livraison",
            "couleurs": "Couleurs ou thème préférés",
            "idees": "Décrivez la surprise que vous imaginez",
        }
        widgets = {**DemandeDecorationForm.Meta.widgets, "destinataire": forms.TextInput()}

