# Formulaires de catalogue
from django import forms

TAILLE_MAX_MODELE = 5 * 1024 * 1024  # 5 Mo


class PersonnalisationProduitForm(forms.Form):
    """Pour les produits personnalisables (muffins, biscuits) : nom à inscrire et modèle."""

    quantite = forms.IntegerField(label="Quantité", min_value=1, max_value=99, initial=1)
    nom_a_inscrire = forms.CharField(label="Nom à inscrire", max_length=60, required=False)
    modele = forms.ImageField(label="Modèle ou photo d'inspiration (facultatif)", required=False)
    precisions = forms.CharField(label="Précisions", required=False, widget=forms.Textarea(attrs={"rows": 3}))

    def clean_modele(self):
        fichier = self.cleaned_data.get("modele")
        if fichier and fichier.size > TAILLE_MAX_MODELE:
            raise forms.ValidationError("L'image est trop lourde (5 Mo maximum).")
        return fichier