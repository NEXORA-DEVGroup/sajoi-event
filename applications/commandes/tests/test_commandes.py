from datetime import date
from decimal import Decimal

from django.test import TestCase

from applications.catalogue.models import Categorie, Produit
from applications.commandes.models import Commande
from applications.commandes.services import creer_commande
from applications.noyau.models import Pays, Ville, ZoneTarifaire
from applications.personnalisation.models import OptionGateau
from applications.tarifs.models import ArticleTarifaire, Tarif
from applications.tarifs.selecteurs import TarifManquant


class CommandeTests(TestCase):
    def setUp(self):
        self.afrique = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        self.intl = ZoneTarifaire.objects.create(code="international", nom="Autres", devise="CAD")
        self.bf = Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=self.afrique)
        self.ca = Pays.objects.create(nom="Canada", code_iso="CA", continent="amerique_nord", zone_tarifaire=self.intl)
        self.ouaga = Ville.objects.create(pays=self.bf, nom="Ouagadougou", active=True)
        self.bobo = Ville.objects.create(pays=self.bf, nom="Bobo-Dioulasso", active=False)
        self.montreal = Ville.objects.create(pays=self.ca, nom="Montréal", active=True)
        part = ArticleTarifaire.objects.create(code="gateau_part", nom="Part")
        etage = ArticleTarifaire.objects.create(code="gateau_etage_supp", nom="Étage")
        d = date(2026, 1, 1)
        Tarif.objects.create(article=part, zone=self.afrique, montant=Decimal("1500"), date_effet=d)
        Tarif.objects.create(article=etage, zone=self.afrique, montant=Decimal("5000"), date_effet=d)
        cat = Categorie.objects.create(nom="Surprise", slug="surprise")
        self.velo = Produit.objects.create(categorie=cat, nom="Vélo", slug="velo", suivre_stock=True, quantite_en_stock=3)
        Tarif.objects.create(article=self.velo.article_tarifaire, zone=self.afrique, montant=Decimal("85000"), date_effet=d)
        livraison = ArticleTarifaire.objects.create(code="livraison", nom="Livraison")
        Tarif.objects.create(article=livraison, zone=self.afrique, montant=Decimal("2000"), date_effet=d)

    def _commande(self, **kw):
        base = dict(client=None, nom_client="Awa", pays_livraison=self.bf, ville_livraison=self.ouaga,
                    adresse_livraison="Somgandé", mode_paiement="livraison",
                    lignes=[{"type": "produit", "produit": self.velo, "quantite": 2}])
        base.update(kw)
        return creer_commande(**base)

    def test_commande_produit_prix_fige_et_stock(self):
        c = self._commande()
        self.assertEqual(c.numero, f"SJ-{c.pk:05d}")
        self.assertEqual(c.total, Decimal("172000"))  # 2 x 85000 + 2000 de livraison
        self.assertEqual(c.devise, "XOF")
        self.velo.refresh_from_db()
        self.assertEqual(self.velo.quantite_en_stock, 1)
        self.assertEqual(c.historique.count(), 1)

    def test_commande_gateau(self):
        gout = OptionGateau.objects.create(type="gout", nom="Vanille")
        c = self._commande(lignes=[{"type": "gateau", "nb_parts": 20, "nb_etages": 2, "options": [gout],
                                    "details": {"nom_sur_gateau": "Awa"}}])
        self.assertEqual(c.total, Decimal("37000"))  # 35000 + 2000 de livraison
        self.assertEqual(c.lignes.first().details["nom_sur_gateau"], "Awa")

    def test_ville_inactive_refusee(self):
        with self.assertRaises(ValueError):
            self._commande(ville_livraison=self.bobo)

    def test_prix_manquant_dans_la_zone(self):
        with self.assertRaises(TarifManquant):
            self._commande(pays_livraison=self.ca, ville_livraison=self.montreal)

    def test_stock_insuffisant(self):
        with self.assertRaises(ValueError):
            self._commande(lignes=[{"type": "produit", "produit": self.velo, "quantite": 5}])

    def test_etapes_dans_lordre(self):
        c = self._commande()
        with self.assertRaises(ValueError):
            c.changer_statut("livree")
        c.changer_statut("en_preparation")
        c.changer_statut("en_livraison")
        c.changer_statut("livree")
        self.assertEqual(c.historique.count(), 4)
        with self.assertRaises(ValueError):
            c.changer_statut("annulee")