from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase

from applications.catalogue.models import Categorie, Produit
from applications.commandes.models import Commande
from applications.commandes.services import creer_commande
from applications.noyau.models import (
    ParametresSite, Pays, SecteurLivraison, TarifLivraison, Ville, ZoneTarifaire,
)
from applications.paiements.models import MoyenPaiement
from applications.tarifs.models import Tarif


class LivraisonTests(TestCase):
    def setUp(self):
        afrique = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        self.bf = Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=afrique)
        self.ouaga = Ville.objects.create(pays=self.bf, nom="Ouagadougou", active=True)
        self.bobo = Ville.objects.create(pays=self.bf, nom="Bobo-Dioulasso", active=True)
        self.p5 = TarifLivraison.objects.create(ville=self.ouaga, libelle="Jusqu'à 5 km", frais=1000, ordre=1)
        self.p15 = TarifLivraison.objects.create(ville=self.ouaga, libelle="10 à 15 km", frais=2500, ordre=3)
        self.gounghin = SecteurLivraison.objects.create(ville=self.ouaga, nom="Gounghin", tarif=self.p5)
        self.pissy = SecteurLivraison.objects.create(ville=self.ouaga, nom="Pissy", tarif=self.p15)
        ParametresSite.charger()
        MoyenPaiement.objects.create(code="livraison", actif=True)
        self.produit = Produit.objects.create(categorie=Categorie.objects.create(nom="S", slug="s"), nom="Vélo", slug="velo")
        Tarif.objects.create(article=self.produit.article_tarifaire, zone=afrique, montant=Decimal("10000"), date_effet=date(2026, 1, 1))

    def _commande(self, **kw):
        base = dict(client=None, nom_client="Awa", pays_livraison=self.bf, ville_livraison=self.ouaga,
                    adresse_livraison="Rue 1", mode_paiement="livraison",
                    lignes=[{"type": "produit", "produit": self.produit, "quantite": 1}])
        base.update(kw)
        return creer_commande(**base)

    def test_les_frais_suivent_le_quartier(self):
        proche = self._commande(secteur_livraison=self.gounghin)
        loin = self._commande(secteur_livraison=self.pissy)
        self.assertEqual(proche.frais_livraison, Decimal("1000"))
        self.assertEqual(proche.total, Decimal("11000"))
        self.assertEqual(loin.frais_livraison, Decimal("2500"))
        self.assertEqual(loin.secteur_nom, "Pissy")

    def test_quartier_obligatoire_si_la_ville_en_a(self):
        with self.assertRaises(ValueError):
            self._commande()

    def test_quartier_d_une_autre_ville_ou_inactif_refuse(self):
        tarif_bobo = TarifLivraison.objects.create(ville=self.bobo, libelle="5 km", frais=1000)
        secteur_bobo = SecteurLivraison.objects.create(ville=self.bobo, nom="Secteur 1", tarif=tarif_bobo)
        with self.assertRaises(ValueError):
            self._commande(secteur_livraison=secteur_bobo)
        SecteurLivraison.objects.filter(pk=self.gounghin.pk).update(actif=False)
        self.gounghin.refresh_from_db()
        with self.assertRaises(ValueError):
            self._commande(secteur_livraison=self.gounghin)

    def test_ville_sans_quartier_garde_l_ancien_comportement(self):
        commande = self._commande(ville_livraison=self.bobo)
        self.assertEqual(commande.frais_livraison, Decimal("0"))
        self.assertIsNone(commande.secteur_livraison)

    def test_un_palier_doit_etre_de_la_meme_ville(self):
        faux = SecteurLivraison(ville=self.bobo, nom="Erreur", tarif=self.p5)
        with self.assertRaises(ValidationError):
            faux.full_clean()

    def test_formulaire_de_commande_avec_quartier(self):
        self.client.post(f"/panier/ajouter/{self.produit.pk}/", {"quantite": 1})
        page = self.client.get("/commande/")
        self.assertContains(page, "Gounghin (Ouagadougou) : livraison 1000 FCFA")
        donnees = {"nom_client": "Awa", "telephone": "70000000", "ville": self.ouaga.pk,
                   "adresse_livraison": "Rue 1", "mode_paiement": "livraison"}
        sans = self.client.post("/commande/", donnees)
        self.assertContains(sans, "Choisissez le quartier")
        self.assertEqual(Commande.objects.count(), 0)
        self.client.post("/commande/", {**donnees, "secteur": self.pissy.pk})
        self.assertEqual(Commande.objects.get().total, Decimal("12500"))  # 10 000 + 2 500

    def test_commande_dans_une_ville_sans_quartier_reste_possible(self):
        self.client.post(f"/panier/ajouter/{self.produit.pk}/", {"quantite": 1})
        self.client.post("/commande/", {"nom_client": "Awa", "telephone": "70000000", "ville": self.bobo.pk,
                                        "adresse_livraison": "Rue 2", "mode_paiement": "livraison"})
        self.assertEqual(Commande.objects.get().total, Decimal("10000"))

    def test_commandes_de_depart(self):
        call_command("charger_livraison", verbosity=0)
        call_command("charger_livraison", verbosity=0)  # relancer ne crée pas de doublons
        self.assertEqual(TarifLivraison.objects.filter(ville=self.bobo).count(), 3)
        self.assertEqual(TarifLivraison.objects.filter(ville=self.bobo, libelle="Plus de 10 à 15 km").get().frais, 2500)

    def test_admin_de_la_ville(self):
        get_user_model().objects.create_superuser("chef", "chef@example.com", "motdepasse")
        self.client.login(username="chef", password="motdepasse")
        r = self.client.get(f"/admin/noyau/ville/{self.ouaga.pk}/change/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Gounghin")