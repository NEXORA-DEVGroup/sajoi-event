from django.core import mail
from django.test import TestCase, override_settings

from applications.comptes.models import User
from applications.commandes.models import Commande
from applications.commandes.reception import jeton, lien_complet
from applications.noyau.models import ParametresSite

from .test_gestion import GestionTests


class LivraisonTests(TestCase):
    """Livreurs multiples : chacun ne voit et ne confirme que ses livraisons ; le client confirme ensuite."""

    setUp = GestionTests.setUp

    def _livreur2(self):
        return User.objects.create_user("l2@e.com", "l2@e.com", "mdp-secret-1", role="livreur", first_name="Moussa")

    def _en_livraison(self, livreur=None):
        self.commande.changer_statut("en_preparation")
        self.commande.livreur = livreur
        self.commande.save()
        self.commande.changer_statut("en_livraison")
        return self.commande

    def _statut(self, nouveau, **extra):
        return self.client.post(f"/gestion/commandes/{self.commande.numero}/statut/", {"statut": nouveau, **extra})

    # --- choix du livreur ---
    def test_le_livreur_est_obligatoire_quand_il_y_en_a(self):
        self.client.force_login(self.patissier)
        self._statut("en_preparation")
        self._statut("en_livraison")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, "en_preparation")

    def test_on_ne_peut_pas_choisir_un_non_livreur(self):
        self.client.force_login(self.patissier)
        self._statut("en_preparation")
        self._statut("en_livraison", livreur=self.client_final.pk)
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, "en_preparation")

    def test_sans_aucun_livreur_la_commande_part_quand_meme(self):
        User.objects.filter(role="livreur").delete()
        self.client.force_login(self.patissier)
        self._statut("en_preparation")
        self._statut("en_livraison")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, "en_livraison")

    def test_le_menu_propose_les_livreurs(self):
        self.client.force_login(self.patissier)
        self.commande.changer_statut("en_preparation")
        self.assertContains(self.client.get("/gestion/commandes/"), "Choisir le livreur")

    # --- chacun ses livraisons ---
    def test_un_livreur_ne_confirme_que_ses_livraisons(self):
        autre = self._livreur2()
        self._en_livraison(livreur=self.livreur)
        self.client.force_login(autre)
        self._statut("livree")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, "en_livraison")
        self.client.force_login(self.livreur)
        self._statut("livree")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, "livree")

    def test_la_page_mes_livraisons_ne_montre_que_les_siennes(self):
        autre = self._livreur2()
        self._en_livraison(livreur=self.livreur)
        self.client.force_login(self.livreur)
        page = self.client.get("/gestion/livraisons/")
        self.assertContains(page, self.commande.numero)
        self.assertContains(page, "Commande livrée avec succès")
        self.assertContains(page, "À encaisser")
        self.client.force_login(autre)
        self.assertNotContains(self.client.get("/gestion/livraisons/"), self.commande.numero)

    def test_un_livreur_ne_voit_que_ses_commandes_dans_la_liste(self):
        autre = self._livreur2()
        self._en_livraison(livreur=self.livreur)
        self.client.force_login(autre)
        self.assertNotContains(self.client.get("/gestion/commandes/"), self.commande.numero)

    def test_le_proprietaire_peut_confirmer_n_importe_quelle_livraison(self):
        self._en_livraison(livreur=self.livreur)
        self.client.force_login(self.proprietaire)
        self._statut("livree")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, "livree")

    # --- confirmation par le client ---
    @override_settings(URL_DU_SITE="https://sajoi.example")
    def test_le_client_recoit_un_email_avec_le_lien_de_confirmation(self):
        self.commande.email = "awa@example.com"
        self.commande.save()
        self._en_livraison(livreur=self.livreur)
        with self.captureOnCommitCallbacks(execute=True):
            self.commande.changer_statut("livree", par=self.livreur)
        envoyes = [m for m in mail.outbox if "confirmez la réception" in m.subject]
        self.assertEqual(len(envoyes), 1)
        self.assertIn("https://sajoi.example/commande/reception/", envoyes[0].body)
        self.assertEqual(envoyes[0].to, ["awa@example.com"])

    def _livree(self):
        self._en_livraison(livreur=self.livreur)
        self.commande.changer_statut("livree", par=self.livreur)
        return f"/commande/reception/{jeton(self.commande)}/"

    def test_un_simple_affichage_du_lien_ne_confirme_rien(self):
        url = self._livree()
        self.assertContains(self.client.get(url), "J'ai bien reçu ma commande")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.reception, "")

    def test_le_client_confirme_la_reception(self):
        url = self._livree()
        self.assertContains(self.client.post(url, {"reponse": "ok"}), "réception confirmée")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.reception, "confirmee")
        self.assertIsNotNone(self.commande.reception_le)

    def test_le_client_signale_un_probleme_et_le_proprietaire_est_prevenu(self):
        site = ParametresSite.charger()
        site.email_contact = "sajoi@example.com"
        site.save()
        url = self._livree()
        self.client.post(url, {"reponse": "probleme", "message": "Il manque un gâteau"})
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.reception, "probleme")
        self.assertEqual(self.commande.probleme_message, "Il manque un gâteau")
        alerte = [m for m in mail.outbox if "Problème de livraison" in m.subject]
        self.assertEqual(len(alerte), 1)
        self.assertIn("Il manque un gâteau", alerte[0].body)
        self.assertEqual(alerte[0].to, ["sajoi@example.com"])
        # le propriétaire voit le problème, puis le marque traité
        self.client.force_login(self.proprietaire)
        self.assertContains(self.client.get("/gestion/commandes/?reception=probleme"), self.commande.numero)
        self.assertContains(self.client.get("/gestion/"), "Problèmes de livraison")
        self.client.post(f"/gestion/commandes/{self.commande.numero}/probleme-traite/")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.reception, "probleme_traite")

    def test_on_ne_repond_qu_une_fois(self):
        url = self._livree()
        self.client.post(url, {"reponse": "ok"})
        self.client.post(url, {"reponse": "probleme", "message": "trop tard"})
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.reception, "confirmee")

    def test_pas_de_reponse_tant_que_la_commande_n_est_pas_livree(self):
        url = f"/commande/reception/{jeton(self.commande)}/"
        self.client.post(url, {"reponse": "ok"})
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.reception, "")

    def test_lien_falsifie_refuse(self):
        self.assertEqual(self.client.get("/commande/reception/n-importe-quoi/").status_code, 404)

    def test_seul_le_proprietaire_traite_un_probleme(self):
        url = self._livree()
        self.client.post(url, {"reponse": "probleme"})
        self.client.force_login(self.patissier)
        self.client.post(f"/gestion/commandes/{self.commande.numero}/probleme-traite/")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.reception, "probleme")
