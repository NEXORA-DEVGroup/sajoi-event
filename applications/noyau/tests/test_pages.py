from datetime import date
from decimal import Decimal

from django.test import TestCase

from applications.catalogue.models import Categorie, Produit
from applications.noyau.models import ParametresSite, Pays, ZoneTarifaire
from applications.tarifs.models import Tarif


class PagesTests(TestCase):
    def setUp(self):
        self.afrique = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        self.intl = ZoneTarifaire.objects.create(code="international", nom="Autres", devise="CAD")
        Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=self.afrique)
        Pays.objects.create(nom="Canada", code_iso="CA", continent="amerique_nord", zone_tarifaire=self.intl)
        ParametresSite.charger()
        self.cat = Categorie.objects.create(nom="Surprise", slug="surprise", description="Cadeaux")
        self.velo = Produit.objects.create(categorie=self.cat, nom="Vélo", slug="velo", description="Un beau vélo")
        art = self.velo.article_tarifaire
        d = date(2026, 1, 1)
        Tarif.objects.create(article=art, zone=self.afrique, montant=Decimal("85000"), date_effet=d)
        Tarif.objects.create(article=art, zone=self.intl, montant=Decimal("250"), date_effet=d)

    def test_accueil(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Vélo")
        self.assertContains(r, "FCFA")

    def test_page_categorie_et_fiche(self):
        self.assertContains(self.client.get("/catalogue/surprise/"), "Vélo")
        r = self.client.get("/catalogue/produit/velo/")
        self.assertContains(r, "Un beau vélo")
        self.assertContains(r, "Burkina Faso")

    def test_le_pays_de_livraison_change_le_prix(self):
        self.client.post("/pays/", {"pays": "CA", "next": "/catalogue/produit/velo/"})
        r = self.client.get("/catalogue/produit/velo/")
        self.assertContains(r, "250")
        self.assertContains(r, "$ CA")
        self.assertNotContains(r, "FCFA")

    def test_redirection_externe_refusee(self):
        r = self.client.post("/pays/", {"pays": "CA", "next": "https://exemple.com/"})
        self.assertEqual(r["Location"], "/")

    def test_pages_inconnues_ou_cachees(self):
        self.assertEqual(self.client.get("/catalogue/inconnue/").status_code, 404)
        Produit.objects.filter(pk=self.velo.pk).update(actif=False)
        self.assertEqual(self.client.get("/catalogue/produit/velo/").status_code, 404)