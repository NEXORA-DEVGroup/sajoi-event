from django.core.management.base import BaseCommand

from applications.abonnements.services import envoyer_rappels


class Command(BaseCommand):
    help = "À lancer chaque jour : rappelle par email les échéances qui arrivent."

    def add_arguments(self, parser):
        parser.add_argument("--jours", type=int, default=3, help="Prévenir combien de jours avant l'échéance.")

    def handle(self, *args, **options):
        envoyes = envoyer_rappels(jours=options["jours"])
        self.stdout.write(self.style.SUCCESS(f"{envoyes} rappel(s) envoyé(s)."))