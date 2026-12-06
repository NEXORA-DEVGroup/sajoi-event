# Messages automatiques par étape (email d'abord, WhatsApp ensuite). Modèles prévus : MessageTemplate, MessageLog
from django.db import models

from applications.commandes.models import Commande


class MessageModele(models.Model):
    """Le texte d'un message automatique : une étape de commande et un canal (email ou WhatsApp)."""

    class Canal(models.TextChoices):
        EMAIL = "email", "Email"
        WHATSAPP = "whatsapp", "WhatsApp"

    evenement = models.CharField(
        "Quand", max_length=30, choices=Commande.Statut.choices,
        help_text="Le message part quand la commande arrive à cette étape.",
    )
    canal = models.CharField(max_length=20, choices=Canal.choices)
    sujet = models.CharField(max_length=200, blank=True, help_text="Pour les emails seulement.")
    corps = models.TextField(
        help_text="Mots remplis automatiquement : {prenom} {numero} {adresse} {total} {devise}"
    )
    actif = models.BooleanField(default=True)

    class Meta:
        verbose_name = "message automatique"
        verbose_name_plural = "messages automatiques"
        ordering = ["evenement", "canal"]
        constraints = [
            models.UniqueConstraint(fields=["evenement", "canal"], name="message_unique_par_canal")
        ]

    def __str__(self):
        return f"{self.get_evenement_display()} ({self.get_canal_display()})"


class JournalMessage(models.Model):
    class Statut(models.TextChoices):
        ENVOYE = "envoye", "Envoyé"
        ECHOUE = "echoue", "Échoué"
        IGNORE = "ignore", "Ignoré"

    commande = models.ForeignKey(Commande, null=True, on_delete=models.SET_NULL, related_name="messages")
    evenement = models.CharField(max_length=30)
    canal = models.CharField(max_length=20)
    destinataire = models.CharField(max_length=200, blank=True)
    sujet = models.CharField(max_length=200, blank=True)
    corps = models.TextField(blank=True)
    statut = models.CharField(max_length=20, choices=Statut.choices)
    erreur = models.TextField(blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "message envoyé"
        verbose_name_plural = "journal des messages"
        ordering = ["-cree_le"]

    def __str__(self):
        return f"{self.canal} vers {self.destinataire or '?'} ({self.get_statut_display()})"