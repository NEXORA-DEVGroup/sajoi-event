from datetime import date
from decimal import Decimal

from django.test import TestCase

from applications.catalogue.models import Categorie, Produit
from applications.catalogue.selecteurs import prix_produit, produits_disponibles
from applications.noyau.models import ZoneTarifaire
from applications.tarifs.models import Tarif


class ProduitTests(TestCase):
    def setUp(self):
        self.zone = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        self.cat = Categorie.objects.create(nom="Surprise", slug="surprise")

    def test_article_tarifaire_cree_automatiquement(self):
        p = Produit.objects.create(categorie=self.cat, nom="Vélo", slug="velo")
        self.assertIsNotNone(p.article_tarifaire)
        self.assertEqual(p.article_tarifaire.code, f"produit-{p.pk}")

    def test_prix_par_zone(self):
        p = Produit.objects.create(categorie=self.cat, nom="Vélo", slug="velo")
        self.assertIsNone(prix_produit(p, self.zone))
        Tarif.objects.create(article=p.article_tarifaire, zone=self.zone,
                             montant=Decimal("85000"), date_effet=date(2026, 1, 1))
        self.assertEqual(prix_produit(p, self.zone, date(2026, 5, 1)).montant, Decimal("85000"))

    def test_stock(self):
        Produit.objects.create(categorie=self.cat, nom="Vélo", slug="velo", suivre_stock=True, quantite_en_stock=0)
        Produit.objects.create(categorie=self.cat, nom="Voiture", slug="voiture", suivre_stock=True, quantite_en_stock=2)
        noms = [p.nom for p in produits_disponibles()]
        self.assertEqual(noms, ["Voiture"])