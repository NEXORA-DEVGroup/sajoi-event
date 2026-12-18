from django.test import TestCase

from applications.commandes.suivi import date_livraison, etapes_suivi

from .test_commandes import CommandeTests


class SuiviEtapesTests(TestCase):
    setUp = CommandeTests.setUp
    _commande = CommandeTests._commande

    def _livree(self):
        c = self._commande()
        for statut in ("en_preparation", "en_livraison", "livree"):
            c.changer_statut(statut)
        return c

    def test_chaque_etape_atteinte_a_sa_date(self):
        c = self._commande()
        c.changer_statut("en_preparation")
        etapes = etapes_suivi(c)
        self.assertEqual([e["etat"] for e in etapes], ["fait", "en_cours", "a_venir", "a_venir"])
        self.assertIsNotNone(etapes[0]["date"])
        self.assertIsNotNone(etapes[1]["date"])
        self.assertIsNone(etapes[2]["date"])
        self.assertIsNone(date_livraison(c))

    def test_commande_livree_toutes_les_etapes_terminees(self):
        c = self._livree()
        etapes = etapes_suivi(c)
        self.assertEqual({e["etat"] for e in etapes}, {"fait"})
        self.assertTrue(all(e["date"] for e in etapes))
        self.assertIsNotNone(date_livraison(c))

    def test_commande_annulee_sans_etapes(self):
        c = self._commande()
        c.changer_statut("annulee")
        self.assertEqual(etapes_suivi(c), [])

    def test_la_page_de_suivi_affiche_les_dates_et_le_message_de_livraison(self):
        c = self._livree()
        c.telephone = "+226 70 11 22 33"
        c.save()
        r = self.client.post("/suivi/", {"numero": c.numero, "contact": "+226 70 11 22 33"})
        self.assertContains(r, "Votre commande a été livrée")
        self.assertContains(r, "Commander à nouveau")
        self.assertNotContains(r, "À venir")
        self.assertNotContains(r, "Étape actuelle")

    def test_commande_en_cours_ne_montre_pas_le_message_de_livraison(self):
        c = self._commande()
        c.telephone = "+226 70 11 22 33"
        c.save()
        r = self.client.post("/suivi/", {"numero": c.numero, "contact": "+226 70 11 22 33"})
        self.assertNotContains(r, "Votre commande a été livrée")
        self.assertContains(r, "À venir")
