from datetime import date
from decimal import Decimal

from django.test import TestCase

from applications.catalogue.models import Categorie, Produit
from applications.commandes.models import Commande
from applications.noyau.models import ParametresSite, Pays, Ville, ZoneTarifaire
from applications.paiements.models import MoyenPaiement
from applications.personnalisation.models import OptionGateau
from applications.tarifs.models import ArticleTarifaire, Tarif


class PanierEtCommandeTests(TestCase):
    def setUp(self):
        self.afrique = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        self.intl = ZoneTarifaire.objects.create(code="international", nom="Autres", devise="CAD")
        self.bf = Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=self.afrique)
        self.ca = Pays.objects.create(nom="Canada", code_iso="CA", continent="amerique_nord", zone_tarifaire=self.intl)
        self.ouaga = Ville.objects.create(pays=self.bf, nom="Ouagadougou", active=True)
        self.montreal = Ville.objects.create(pays=self.ca, nom="Montréal", active=True)
        ParametresSite.charger()
        MoyenPaiement.objects.create(code="livraison", actif=True)
        cat = Categorie.objects.create(nom="Surprise", slug="surprise")
        self.velo = Produit.objects.create(categorie=cat, nom="Vélo", slug="velo")
        self.sans_prix = Produit.objects.create(categorie=cat, nom="Voiture", slug="voiture")
        d = date(2026, 1, 1)
        Tarif.objects.create(article=self.velo.article_tarifaire, zone=self.afrique, montant=Decimal("85000"), date_effet=d)
        Tarif.objects.create(article=self.velo.article_tarifaire, zone=self.intl, montant=Decimal("250"), date_effet=d)
        for code, nom, montant in [("gateau_part", "Part", "1500"), ("gateau_etage_supp", "Étage", "5000")]:
            art = ArticleTarifaire.objects.create(code=code, nom=nom)
            Tarif.objects.create(article=art, zone=self.afrique, montant=Decimal(montant), date_effet=d)

    def _ajouter(self, quantite=2):
        return self.client.post(f"/panier/ajouter/{self.velo.pk}/", {"quantite": quantite})

    def _donnees(self, **kw):
        base = {"nom_client": "Awa Traoré", "telephone": "+226 70 00 00 00", "email": "awa@example.com",
                "ville": self.ouaga.pk, "adresse_livraison": "Somgandé", "mode_paiement": "livraison"}
        base.update(kw)
        return base

    def test_panier_calcule_selon_le_pays(self):
        self._ajouter(2)
        self.assertContains(self.client.get("/panier/"), "170")  # 2 x 85 000
        self.client.post("/pays/", {"pays": "CA", "next": "/panier/"})
        r = self.client.get("/panier/")
        self.assertContains(r, "500")  # 2 x 250
        self.assertContains(r, "$ CA")

    def test_article_sans_prix_bloque_la_commande(self):
        self.client.post(f"/panier/ajouter/{self.sans_prix.pk}/", {"quantite": 1})
        self.assertContains(self.client.get("/panier/"), "indisponible")
        self.assertRedirects(self.client.get("/commande/"), "/panier/")

    def test_commande_complete_puis_confirmation_et_suivi(self):
        self._ajouter(2)
        r = self.client.post("/commande/", self._donnees())
        c = Commande.objects.get()
        self.assertRedirects(r, f"/commande/confirmation/{c.numero}/")
        self.assertEqual(c.total, Decimal("170000"))
        self.assertEqual(c.devise, "XOF")
        self.assertContains(self.client.get(f"/commande/confirmation/{c.numero}/"), c.numero)
        self.assertEqual(self.client.get("/panier/").context["lignes"], [])  # panier vidé
        # suivi avec le bon contact (téléphone écrit autrement)
        r = self.client.post("/suivi/", {"numero": c.numero.lower(), "contact": "70000000"})
        self.assertContains(r, "Commande reçue")
        self.assertContains(r, "Étape actuelle")

    def test_suivi_refuse_un_mauvais_contact(self):
        self._ajouter(1)
        self.client.post("/commande/", self._donnees())
        c = Commande.objects.get()
        r = self.client.post("/suivi/", {"numero": c.numero, "contact": "autre@example.com"})
        self.assertContains(r, "Aucune commande ne correspond")
        self.assertNotContains(r, "Étape actuelle")

    def test_confirmation_reservee_a_son_auteur(self):
        self._ajouter(1)
        self.client.post("/commande/", self._donnees())
        c = Commande.objects.get()
        autre = self.client_class()
        self.assertRedirects(autre.get(f"/commande/confirmation/{c.numero}/"), "/suivi/")

    def test_ville_hors_pays_refusee(self):
        self._ajouter(1)
        r = self.client.post("/commande/", self._donnees(ville=self.montreal.pk))
        self.assertEqual(Commande.objects.count(), 0)
        self.assertEqual(r.status_code, 200)

    def test_gateau_dans_le_panier(self):
        gout = OptionGateau.objects.create(type="gout", nom="Vanille")
        session = self.client.session
        session["panier"] = [{"type": "gateau", "nb_parts": 20, "nb_etages": 2,
                              "options_ids": [gout.pk], "details": {"nom_sur_gateau": "Awa"}}]
        session.save()
        self.assertContains(self.client.get("/panier/"), "35")  # 20 x 1500 + 5000 = 35 000
        self.client.post("/commande/", self._donnees())
        self.assertEqual(Commande.objects.get().total, Decimal("35000"))


class LivraisonOfferteTests(TestCase):
    """Réutilise la même mise en place : zone Afrique, un vélo à 85 000 F, une livraison à 2 000 F."""

    def setUp(self):
        PanierEtCommandeTests.setUp(self)
        art = ArticleTarifaire.objects.create(code="livraison", nom="Livraison")
        Tarif.objects.create(article=art, zone=self.afrique, montant=Decimal("2000"), date_effet=date(2026, 1, 1))

    _ajouter = PanierEtCommandeTests._ajouter
    _donnees = PanierEtCommandeTests._donnees

    def _seuil(self, valeur):
        self.afrique.seuil_livraison_gratuite = valeur
        self.afrique.save()

    def test_sans_seuil_la_livraison_reste_payante(self):
        self._ajouter(2)
        self.client.post("/commande/", self._donnees())
        c = Commande.objects.get()
        self.assertEqual(c.frais_livraison, Decimal("2000"))
        self.assertEqual(c.total, Decimal("172000"))
        self.assertNotContains(self.client.get("/panier/"), "livraison offerte")

    def test_sous_le_seuil_le_panier_indique_ce_qui_manque(self):
        self._seuil(Decimal("100000"))
        self._ajouter(1)
        r = self.client.get("/panier/")
        self.assertContains(r, "Plus que")
        self.assertContains(r, "15")  # 100 000 - 85 000
        self.client.post("/commande/", self._donnees())
        self.assertEqual(Commande.objects.get().frais_livraison, Decimal("2000"))

    def test_au_seuil_la_livraison_est_offerte(self):
        self._seuil(Decimal("100000"))
        self._ajouter(2)
        self.assertContains(self.client.get("/panier/"), "Livraison offerte pour cette commande")
        self.client.post("/commande/", self._donnees())
        c = Commande.objects.get()
        self.assertEqual(c.frais_livraison, Decimal("0"))
        self.assertEqual(c.total, Decimal("170000"))
