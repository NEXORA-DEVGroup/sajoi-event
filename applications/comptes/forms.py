# Formulaires de comptes
from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm, UsernameField

from applications.noyau.models import Pays

from .models import User


class InscriptionForm(forms.ModelForm):
    password1 = forms.CharField(label="Mot de passe", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Confirmer le mot de passe", widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "telephone", "pays_residence"]
        labels = {
            "first_name": "Prénom", "last_name": "Nom", "email": "Email",
            "telephone": "Téléphone", "pays_residence": "Pays de résidence",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nom in ("first_name", "last_name", "email"):
            self.fields[nom].required = True
        self.fields["telephone"].required = False
        self.fields["pays_residence"].required = False
        self.fields["pays_residence"].queryset = Pays.objects.filter(actif=True)

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists() or User.objects.filter(username__iexact=email).exists():
            raise forms.ValidationError("Un compte existe déjà avec cet email.")
        return email

    def clean(self):
        donnees = super().clean()
        p1, p2 = donnees.get("password1"), donnees.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Les deux mots de passe ne sont pas identiques.")
        elif p1:
            try:
                password_validation.validate_password(p1)
            except forms.ValidationError as erreur:
                self.add_error("password1", erreur)
        return donnees

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = user.email  # l'email sert d'identifiant de connexion
        user.role = User.Role.CLIENT
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


class ConnexionForm(AuthenticationForm):
    username = UsernameField(label="Email", widget=forms.TextInput(attrs={"autofocus": True}))
    error_messages = {
        "invalid_login": "Email ou mot de passe incorrect.",
        "inactive": "Ce compte est désactivé.",
    }

    def clean_username(self):
        return self.cleaned_data["username"].strip().lower()


class ProfilForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "telephone", "pays_residence", "ville_residence"]
        labels = {
            "first_name": "Prénom", "last_name": "Nom", "telephone": "Téléphone",
            "pays_residence": "Pays de résidence", "ville_residence": "Ville de résidence",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["pays_residence"].queryset = Pays.objects.filter(actif=True)