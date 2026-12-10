from django.core.management.base import BaseCommand

from applications.noyau.models import ParametresSite, Pays, Ville, ZoneTarifaire


class Command(BaseCommand):
    help = "Crée les zones de prix, les pays, les villes de départ et les paramètres du site."

    def handle(self, *args, **options):
        afrique, _ = ZoneTarifaire.objects.get_or_create(
            code="afrique", defaults={"nom": "Afrique", "devise": "XOF"}
        )
        international, _ = ZoneTarifaire.objects.get_or_create(
            code="international",
            defaults={"nom": "Autres continents", "devise": "CAD"},
        )

        burkina, _ = Pays.objects.get_or_create(
            code_iso="BF",
            defaults={"nom": "Burkina Faso", "continent": "afrique", "zone_tarifaire": afrique},
        )
        canada, _ = Pays.objects.get_or_create(
            code_iso="CA",
            defaults={"nom": "Canada", "continent": "amerique_nord", "zone_tarifaire": international},
        )

        # Villes de départ choisies par le client
        Ville.objects.get_or_create(pays=burkina, nom="Ouagadougou", defaults={"active": True})
        Ville.objects.get_or_create(pays=burkina, nom="Bobo-Dioulasso", defaults={"active": True})
        # Désactivée tant que les frais de livraison au kilomètre ne sont pas confirmés
        Ville.objects.get_or_create(pays=canada, nom="Trois-Rivières", defaults={"active": False})

        site = ParametresSite.charger()
        if not site.adresse:
            site.adresse = "Somgandé, Ouagadougou, Burkina Faso"
            site.telephone_burkina = "(+226) 04 42 32 32"
            site.telephone_canada = "(+1) 819-384-1517"
            site.email_contact = "sajoievent@gmail.com"
            site.save()

        self.stdout.write(self.style.SUCCESS("Données initiales créées."))