from datetime import date
from decimal import Decimal

from django.test import TestCase

from applications.catalogue.models import Categorie, Produit
from applications.commandes.services import creer_commande
from applications.noyau.models import Pays, Ville, ZoneTarifaire
from applications.paiements.fournisseurs.base import PrestataireNonConfigure
from applications.paiements.models import MoyenPaiement, Paiement
from applications.paiements.services import initier_paiement
from applications.tarifs.models import Tarif


class PaiementTests(TestCase):
    def setUp(self):
        zone = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        pays = Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=zone)
        self.ville = Ville.objects.create(pays=pays, nom="Ouagadougou", active=True)
        self.pays = pays
        produit = Produit.objects.create(categorie=Categorie.objects.create(nom="S", slug="s"), nom="Vélo", slug="velo")
        Tarif.objects.create(article=produit.article_tarifaire, zone=zone, montant=Decimal("85000"), date_effet=date(2026, 1, 1))
        self.produit = produit
        MoyenPaiement.objects.create(code="livraison", actif=True)
        MoyenPaiement.objects.create(code="carte", actif=True)
        MoyenPaiement.objects.create(code="mobile_money", actif=False)

    def _commande(self, mode):
        return creer_commande(
            client=None, nom_client="Awa", pays_livraison=self.pays, ville_livraison=self.ville,
            adresse_livraison="Somgandé", mode_paiement=mode,
            lignes=[{"type": "produit", "produit": self.produit, "quantite": 1}],
        )

    def test_paiement_livraison_en_attente_puis_encaisse_a_la_livraison(self):
        c = self._commande("livraison")
        paiement, _ = initier_paiement(c)
        self.assertEqual(paiement.montant, Decimal("85000"))
        self.assertEqual(paiement.statut, Paiement.Statut.EN_ATTENTE)
        c.changer_statut("en_preparation")
        c.changer_statut("en_livraison")
        c.changer_statut("livree")
        paiement.refresh_from_db()
        self.assertEqual(paiement.statut, Paiement.Statut.REUSSI)

    def test_moyen_desactive_refuse(self):
        with self.assertRaises(ValueError):
            initier_paiement(self._commande("mobile_money"))

    def test_carte_non_branchee(self):
        with self.assertRaises(PrestataireNonConfigure):
            initier_paiement(self._commande("carte"))
        self.assertEqual(Paiement.objects.count(), 0)  # rien d'enregistré si ça échoue