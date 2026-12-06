# Paiement carte, Mobile Money, à la livraison ; prestataires interchangeables. Modèles prévus : Payment, PaymentMethod, PaymentProviderConfig
from django.db import models

from applications.commandes.models import Commande


class MoyenPaiement(models.Model):
    """Un moyen de paiement que l'administrateur peut activer ou désactiver."""

    code = models.CharField(max_length=20, unique=True, choices=Commande.ModePaiement.choices)
    actif = models.BooleanField(default=False)
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "moyen de paiement"
        verbose_name_plural = "moyens de paiement"
        ordering = ["ordre", "code"]

    def __str__(self):
        return self.get_code_display()


class Paiement(models.Model):
    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente"
        REUSSI = "reussi", "Réussi"
        ECHOUE = "echoue", "Échoué"
        REMBOURSE = "rembourse", "Remboursé"

    commande = models.ForeignKey(Commande, on_delete=models.PROTECT, related_name="paiements")
    mode = models.CharField(max_length=20, choices=Commande.ModePaiement.choices)
    montant = models.DecimalField(max_digits=12, decimal_places=2)
    devise = models.CharField(max_length=3)
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.EN_ATTENTE)
    reference_externe = models.CharField(max_length=120, blank=True)
    details = models.JSONField(default=dict, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "paiement"
        verbose_name_plural = "paiements"
        ordering = ["-cree_le"]

    def __str__(self):
        return f"{self.commande} : {self.montant} {self.devise} ({self.get_statut_display()})"