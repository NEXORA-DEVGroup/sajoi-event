from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Utilisateur du site : client ou membre de l'équipe SAJOI."""

    class Role(models.TextChoices):
        CLIENT = "client", "Client"
        PROPRIETAIRE = "proprietaire", "Propriétaire"
        PATISSIER = "patissier", "Pâtissier"
        LIVREUR = "livreur", "Livreur"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CLIENT)
    telephone = models.CharField(max_length=30, blank=True)

    # Pays de résidence : sert seulement à préremplir les formulaires.
    # Le prix dépend du pays de LIVRAISON, pas du pays de l'acheteur.
    pays_residence = models.ForeignKey(
        "noyau.Pays", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    ville_residence = models.CharField(max_length=80, blank=True)

    email_verifie = models.BooleanField(default=False)
    telephone_verifie = models.BooleanField(default=False)  # inactif pour l'instant (SMS)
    date_verification = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.get_full_name() or self.username