from django.core.management.base import BaseCommand

from applications.paiements.models import MoyenPaiement

MOYENS = [
    ("livraison", True, 1),    # prêt : rien à brancher
    ("mobile_money", False, 2),  # désactivé tant que le prestataire n'est pas branché
    ("carte", False, 3),         # idem
]


class Command(BaseCommand):
    help = "Crée les 3 moyens de paiement. Seul le paiement à la livraison est actif au départ."

    def handle(self, *args, **options):
        for code, actif, ordre in MOYENS:
            MoyenPaiement.objects.get_or_create(code=code, defaults={"actif": actif, "ordre": ordre})
        self.stdout.write(self.style.SUCCESS("Moyens de paiement prêts."))