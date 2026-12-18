from django.core.management.base import BaseCommand

from applications.noyau.models import ParametresSite

# Tirées du certificat d'immatriculation fourni par le client. Seuls les champs encore vides sont remplis.
INFOS = {
    "raison_sociale": "SAJOI EVENT",
    "forme_juridique": "SARL unipersonnelle",
    "numero_registre": "BF-OUA-01-2025-B13-14858",
    "numero_fiscal": "00284778W",
    "responsable_publication": "OKOKO Gustave Aristide, gérant",
    "adresse": "S/C 11 160 CMS OUAGA 11, Ouagadougou (secteur 42, section YE, lot 20, parcelle 14)",
}


class Command(BaseCommand):
    help = "Remplit les informations légales de SAJOI Event (RCCM, IFU, forme juridique...) sans écraser l'existant."

    def handle(self, *args, **options):
        site = ParametresSite.charger()
        remplis = []
        for champ, valeur in INFOS.items():
            if not getattr(site, champ):
                setattr(site, champ, valeur)
                remplis.append(champ)
        site.save()
        self.stdout.write(self.style.SUCCESS(f"Informations légales : {len(remplis)} champ(s) rempli(s). Reste à compléter : hébergeur."))
