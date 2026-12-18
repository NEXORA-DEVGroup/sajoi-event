from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from applications.commandes.models import HistoriqueStatut

from applications.commandes.reception import envoyer_demande_confirmation

from .services import notifier_commande


@receiver(post_save, sender=HistoriqueStatut)
def notifier_changement_de_statut(sender, instance, created, **kwargs):
    """Chaque nouvelle étape de commande déclenche ses messages, une fois la commande bien enregistrée."""
    if created:
        commande, statut = instance.commande, instance.statut
        transaction.on_commit(lambda: notifier_commande(commande, statut))
        if statut == "livree":
            transaction.on_commit(lambda: envoyer_demande_confirmation(commande))
