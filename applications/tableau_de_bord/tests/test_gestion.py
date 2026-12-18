from datetime import date
from decimal import Decimal

from django.test import TestCase

from applications.catalogue.models import Categorie, Produit
from applications.commandes.models import Commande
from applications.commandes.services import creer_commande
from applications.comptes.models import User
from applications.noyau.models import ParametresSite, Pays, Ville, ZoneTarifaire
from applications.paiements.models import MoyenPaiement
from applications.tarifs.models import Tarif


class GestionTests(TestCase):
    def setUp(self):
        afrique = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        self.bf = Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=afrique)
        self.ouaga = Ville.objects.create(pays=self.bf, nom="Ouagadougou", active=True)
        ParametresSite.charger()
        MoyenPaiement.objects.create(code="livraison", actif=True)
        self.produit = Produit.objects.create(categorie=Categorie.objects.create(nom="S", slug="s"), nom="Vélo", slug="velo",
                                              suivre_stock=True, quantite_en_stock=2)
        Tarif.objects.create(article=self.produit.article_tarifaire, zone=afrique, montant=Decimal("85000"), date_effet=date(2026, 1, 1))
        self.commande = creer_commande(
            client=None, nom_client="Awa", pays_livraison=self.bf, ville_livraison=self.ouaga,
            adresse_livraison="Somgandé", mode_paiement="livraison",
            lignes=[{"type": "produit", "produit": self.produit, "quantite": 1}],
        )
        self.proprietaire = User.objects.create_user("p@e.com", "p@e.com", "mdp-secret-1", role="proprietaire")
        self.patissier = User.objects.create_user("pa@e.com", "pa@e.com", "mdp-secret-1", role="patissier")
        self.livreur = User.objects.create_user("l@e.com", "l@e.com", "mdp-secret-1", role="livreur")
        self.client_final = User.objects.create_user("c@e.com", "c@e.com", "mdp-secret-1")

    def _statut(self, nouveau, **extra):
        return self.client.post(f"/gestion/commandes/{self.commande.numero}/statut/", {"statut": nouveau, **extra})

    def test_acces_reserve_a_l_equipe(self):
        self.assertEqual(self.client.get("/gestion/").status_code, 302)  # connexion demandée
        self.client.force_login(self.client_final)
        self.assertEqual(self.client.get("/gestion/").status_code, 403)
        self.client.force_login(self.livreur)
        self.assertRedirects(self.client.get("/gestion/"), "/gestion/livraisons/")  # le livreur va droit à ses livraisons
        self.assertEqual(self.client.get("/gestion/livraisons/").status_code, 200)

    def test_tableau_de_bord_affiche_chiffres_et_stock_faible(self):
        self.client.force_login(self.proprietaire)
        r = self.client.get("/gestion/")
        self.assertContains(r, self.commande.numero)
        self.assertContains(r, "Stock faible")
        self.assertContains(r, "Passer en préparation")

    def test_patissier_prepare_puis_envoie_en_livraison(self):
        self.client.force_login(self.patissier)
        self._statut("en_preparation")
        self._statut("en_livraison", livreur=self.livreur.pk)
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, "en_livraison")
        self.assertEqual(self.commande.livreur, self.livreur)
        self.assertEqual(self.commande.historique.filter(par=self.patissier).count(), 2)

    def test_patissier_ne_peut_pas_livrer_ni_annuler(self):
        self.client.force_login(self.patissier)
        self.commande.changer_statut("en_preparation")
        self.commande.changer_statut("en_livraison")
        self._statut("livree")
        self._statut("annulee")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, "en_livraison")

    def test_livreur_ne_fait_que_la_livraison(self):
        self.client.force_login(self.livreur)
        self._statut("en_preparation")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, "recue")
        self.commande.changer_statut("en_preparation")
        self.commande.changer_statut("en_livraison")
        self.commande.livreur = self.livreur
        self.commande.save()
        self._statut("livree")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, "livree")

    def test_proprietaire_annule_et_ordre_respecte(self):
        self.client.force_login(self.proprietaire)
        r = self.client.post(f"/gestion/commandes/{self.commande.numero}/statut/", {"statut": "livree"}, follow=True)
        self.assertContains(r, "étape suivante")  # on ne saute pas d'étape
        self._statut("annulee")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, "annulee")

    def test_liste_filtrable_par_statut(self):
        self.client.force_login(self.proprietaire)
        self.assertContains(self.client.get("/gestion/commandes/?statut=recue"), self.commande.numero)
        self.assertNotContains(self.client.get("/gestion/commandes/?statut=livree"), self.commande.numero)

    def test_un_client_ne_peut_pas_changer_un_statut(self):
        self.client.force_login(self.client_final)
        self.assertEqual(self._statut("en_preparation").status_code, 403)
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, "recue")

    def test_commande_prerempli_pour_un_client_connecte(self):
        self.client_final.first_name, self.client_final.last_name = "Issa", "Sawadogo"
        self.client_final.telephone = "76543210"
        self.client_final.save()
        self.client.force_login(self.client_final)
        self.client.post(f"/panier/ajouter/{self.produit.pk}/", {"quantite": 1})
        r = self.client.get("/commande/")
        self.assertContains(r, "Issa Sawadogo")
        self.assertContains(r, "76543210")
        self.assertContains(r, "c@e.com")