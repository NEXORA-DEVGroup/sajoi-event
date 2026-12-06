from datetime import date
from decimal import Decimal
from unittest import mock

from django.core import mail, signing
from django.test import TestCase

from applications.catalogue.models import Categorie, Produit
from applications.commandes.services import creer_commande
from applications.comptes.models import User
from applications.comptes.services import SALT, confirmer_email
from applications.noyau.models import ParametresSite, Pays, Ville, ZoneTarifaire
from applications.notifications.models import JournalMessage
from applications.tarifs.models import Tarif


class ComptesTests(TestCase):
    def setUp(self):
        afrique = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        self.bf = Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=afrique)
        self.ouaga = Ville.objects.create(pays=self.bf, nom="Ouagadougou", active=True)
        ParametresSite.charger()
        self.produit = Produit.objects.create(categorie=Categorie.objects.create(nom="S", slug="s"), nom="Vélo", slug="velo")
        Tarif.objects.create(article=self.produit.article_tarifaire, zone=afrique, montant=Decimal("85000"), date_effet=date(2026, 1, 1))

    def _inscription(self, **kw):
        base = {"first_name": "Awa", "last_name": "Traoré", "email": "Awa@Example.com", "telephone": "70000000",
                "pays_residence": self.bf.pk, "password1": "Motdepasse-2026", "password2": "Motdepasse-2026"}
        base.update(kw)
        return self.client.post("/comptes/inscription/", base)

    def test_inscription_connecte_et_envoie_le_lien(self):
        with self.captureOnCommitCallbacks(execute=True):
            r = self._inscription()
        self.assertRedirects(r, "/comptes/profil/")
        user = User.objects.get()
        self.assertEqual(user.username, "awa@example.com")
        self.assertEqual(user.role, "client")
        self.assertFalse(user.email_verifie)
        self.assertEqual(len(mail.outbox), 1)
        lien = [m for m in mail.outbox[0].body.split() if "/comptes/confirmer/" in m][0]
        self.assertContains(self.client.get(lien.split("testserver")[1]), "Email confirmé")
        user.refresh_from_db()
        self.assertTrue(user.email_verifie)
        self.assertIsNotNone(user.date_verification)
        self.assertEqual(JournalMessage.objects.filter(evenement="confirmation_compte", statut="envoye").count(), 1)

    def test_email_deja_utilise_refuse_meme_en_majuscules(self):
        self._inscription()
        self.client.post("/comptes/deconnexion/")
        r = self._inscription(email="AWA@EXAMPLE.COM")
        self.assertContains(r, "existe déjà")
        self.assertEqual(User.objects.count(), 1)

    def test_mots_de_passe_refuses(self):
        self.assertContains(self._inscription(password2="Autre-chose-2026"), "pas identiques")
        self.assertContains(self._inscription(password1="123", password2="123"), "trop court")
        self.assertEqual(User.objects.count(), 0)

    def test_connexion_par_email_sans_tenir_compte_des_majuscules(self):
        self._inscription()
        self.client.post("/comptes/deconnexion/")
        r = self.client.post("/comptes/connexion/", {"username": "AWA@example.com", "password": "Motdepasse-2026"})
        self.assertEqual(r.status_code, 302)
        faux = self.client_class().post("/comptes/connexion/", {"username": "awa@example.com", "password": "mauvais"})
        self.assertContains(faux, "incorrect")

    def test_lien_invalide_ou_expire(self):
        self.assertIsNone(confirmer_email("n-importe-quoi"))
        self._inscription()
        user = User.objects.get()
        token = signing.dumps({"uid": user.pk}, salt=SALT)
        with mock.patch("django.core.signing.time.time", return_value=__import__("time").time() + 4 * 24 * 3600):
            self.assertIsNone(confirmer_email(token))
        self.assertIsNotNone(confirmer_email(token))

    def test_pages_reservees_aux_comptes_connectes(self):
        r = self.client.get("/comptes/commandes/")
        self.assertRedirects(r, "/comptes/connexion/?next=/comptes/commandes/")

    def test_historique_limite_a_ses_propres_commandes(self):
        self._inscription()
        moi = User.objects.get()
        autre = User.objects.create_user("autre@example.com", "autre@example.com", "x" * 12)
        ligne = [{"type": "produit", "produit": self.produit, "quantite": 1}]
        commun = dict(nom_client="Awa", pays_livraison=self.bf, ville_livraison=self.ouaga,
                      adresse_livraison="Somgandé", mode_paiement="livraison", lignes=ligne)
        mienne = creer_commande(client=moi, **commun)
        pas_la_mienne = creer_commande(client=autre, **commun)
        liste = self.client.get("/comptes/commandes/")
        self.assertContains(liste, mienne.numero)
        self.assertNotContains(liste, pas_la_mienne.numero)
        self.assertContains(self.client.get(f"/comptes/commandes/{mienne.numero}/"), "Commande reçue")
        self.assertEqual(self.client.get(f"/comptes/commandes/{pas_la_mienne.numero}/").status_code, 404)

    def test_modifier_son_profil(self):
        self._inscription()
        r = self.client.post("/comptes/profil/", {"first_name": "Awa", "last_name": "Ouédraogo",
                                                   "telephone": "71111111", "ville_residence": "Bobo"})
        self.assertContains(r, "Modifications enregistrées")
        self.assertEqual(User.objects.get().last_name, "Ouédraogo")