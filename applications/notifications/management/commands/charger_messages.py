from django.core.management.base import BaseCommand

from applications.notifications.models import MessageModele

SIGNATURE = "\n\nL'équipe SAJOI Event"

MESSAGES = {
    "recue": (
        "Votre commande {numero} est bien reçue",
        "Bonjour {prenom}, votre commande {numero} est bien reçue. Total : {total} {devise}. "
        "Nous vous tenons informé(e) de chaque étape.",
    ),
    "en_preparation": (
        "Votre commande {numero} est en préparation",
        "Bonjour {prenom}, votre commande {numero} est en préparation.",
    ),
    "en_livraison": (
        "Votre commande {numero} est en route",
        "Bonjour {prenom}, votre commande {numero} est en cours de livraison vers {adresse}.",
    ),
    "livree": (
        "Votre commande {numero} est livrée",
        "Bonjour {prenom}, votre commande {numero} est livrée. Merci de votre confiance chez SAJOI Event.",
    ),
    "annulee": (
        "Votre commande {numero} est annulée",
        "Bonjour {prenom}, votre commande {numero} a été annulée. Contactez-nous pour toute question.",
    ),
}


class Command(BaseCommand):
    help = "Crée les messages automatiques : email actif, WhatsApp inactif (pas encore branché)."

    def handle(self, *args, **options):
        for evenement, (sujet, corps) in MESSAGES.items():
            MessageModele.objects.get_or_create(
                evenement=evenement, canal="email",
                defaults={"sujet": sujet, "corps": corps + SIGNATURE, "actif": True},
            )
            MessageModele.objects.get_or_create(
                evenement=evenement, canal="whatsapp",
                defaults={"sujet": "", "corps": corps + SIGNATURE, "actif": False},
            )
        self.stdout.write(self.style.SUCCESS("Messages automatiques prêts."))