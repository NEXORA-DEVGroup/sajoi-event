from django.core.management.base import BaseCommand

from applications.abonnements.services import marquer_retards


class Command(BaseCommand):
    help = "À lancer chaque jour : échéances en retard, abonnements suspendus ou terminés."

    def add_arguments(self, parser):
        parser.add_argument("--jours-de-grace", type=int, default=None,
                            help="Remplace le réglage « jours de retard tolérés ».")

    def handle(self, *args, **options):
        retards, suspendus, termines = marquer_retards(jours_de_grace=options["jours_de_grace"])
        self.stdout.write(self.style.SUCCESS(
            f"{retards} échéance(s) en retard, {suspendus} abonnement(s) suspendu(s), {termines} terminé(s)."
        ))