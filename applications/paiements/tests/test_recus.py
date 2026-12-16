from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import TestCase

from applications.abonnements.models import FormuleAbonnement
from applications.abonnements.services import marquer_payee, souscrire
from applications.catalogue.models import Categorie, Produit
from applications.commandes.services import creer_commande
from applications.noyau.models import Pays, Ville, ZoneTarifaire
from applications.paiements.models import MoyenPaiement, Paiement
from applications.paiements.recus import recu_commande_pdf, recu_echeance_pdf
from applications.paiements.services import confirmer_paiement, initier_paiement
from applications.tarifs.models import Tarif

User = get_user_model()


class RecusTests(TestCase):
    def setUp(self):
        self.zone = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        self.pays = Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=self.zone)
        ville = Ville.objects.create(pays=self.pays, nom="Ouagadougou", active=True)
        produit = Produit.objects.create(categorie=Categorie.objects.create(nom="S", slug="s"), nom="Arche de ballons", slug="arche")
        Tarif.objects.create(article=produit.article_tarifaire, zone=self.zone, montant=Decimal("25000"), date_effet=date(2026, 1, 1))
        MoyenPaiement.objects.create(code="livraison", actif=True)
        MoyenPaiement.objects.create(code="carte", actif=True)
        self.awa = User.objects.create_user("awa@example.com", "awa@example.com", "mdp-secret-1", first_name="Awa", last_name="Traoré")
        self.commande = creer_commande(
            client=self.awa, nom_client="Awa Traoré", email="awa@example.com", pays_livraison=self.pays, ville_livraison=ville,
            adresse_livraison="Somgandé", mode_paiement="carte",
            lignes=[{"type": "produit", "produit": produit, "quantite": 1}],
        )
        self.paiement = Paiement.objects.create(
            commande=self.commande, mode="carte", montant=self.commande.total, devise=self.commande.devise)

    def test_pas_de_recu_tant_que_le_paiement_n_est_pas_reussi(self):
        with self.assertRaises(ValueError):
            recu_commande_pdf(self.paiement)
        self.client.force_login(self.awa)
        self.assertEqual(self.client.get(f"/paiements/recu/commande/{self.commande.numero}/").status_code, 404)

    def test_confirmation_cree_un_pdf_et_l_envoie_par_email(self):
        confirmer_paiement(self.paiement, reference="TX-123")
        pdf = recu_commande_pdf(self.paiement)
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertEqual(len(mail.outbox), 1)
        nom, contenu, type_mime = mail.outbox[0].attachments[0]
        self.assertTrue(nom.startswith("REC-") and nom.endswith(".pdf"))
        self.assertEqual(type_mime, "application/pdf")
        self.assertTrue(contenu.startswith(b"%PDF"))

    def test_confirmer_deux_fois_n_envoie_qu_un_seul_recu(self):
        confirmer_paiement(self.paiement)
        confirmer_paiement(self.paiement)
        self.assertEqual(len(mail.outbox), 1)

    def test_le_paiement_a_la_livraison_n_a_pas_de_recu(self):
        p = Paiement.objects.create(commande=self.commande, mode="livraison", montant=1, devise="XOF", statut="reussi")
        with self.assertRaises(ValueError):
            recu_commande_pdf(p)

    def test_telechargement_reserve_au_client_au_personnel_ou_a_la_session(self):
        confirmer_paiement(self.paiement)
        url = f"/paiements/recu/commande/{self.commande.numero}/"
        self.assertEqual(self.client.get(url).status_code, 404)  # inconnu
        self.client.force_login(self.awa)
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertIn("attachment", r["Content-Disposition"])
        self.client.logout()
        autre = User.objects.create_user("x@e.com", "x@e.com", "mdp-secret-1")
        self.client.force_login(autre)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.logout()
        personnel = User.objects.create_user("eq@e.com", "eq@e.com", "mdp-secret-1", is_staff=True)
        self.client.force_login(personnel)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.logout()
        session = self.client.session
        session["derniere_commande"] = self.commande.numero
        session.save()
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_le_suivi_avec_le_bon_contact_donne_acces_au_recu(self):
        confirmer_paiement(self.paiement)
        url = f"/paiements/recu/commande/{self.commande.numero}/"
        r = self.client.post("/suivi/", {"numero": self.commande.numero, "contact": "awa@example.com"})
        self.assertContains(r, "Télécharger mon reçu")
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_recu_d_une_echeance_payee_en_ligne(self):
        call_command("charger_abonnements", verbosity=0)
        formule = FormuleAbonnement.objects.get(code="confort")
        abonnement = souscrire(client=self.awa, formule=formule, type_abonne="simple", rythme="annuel", pays_service=self.pays)
        echeance = abonnement.echeances.first()
        marquer_payee(echeance, mode="carte", reference="TX-9")
        self.assertEqual(len(mail.outbox), 1)
        self.assertTrue(recu_echeance_pdf(echeance).startswith(b"%PDF"))
        self.client.force_login(self.awa)
        url = f"/abonnements/{abonnement.numero}/echeances/{echeance.rang}/recu/"
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertContains(self.client.get(f"/abonnements/{abonnement.numero}/"), "Reçu PDF")

    def test_echeance_payee_a_la_main_n_a_pas_de_recu(self):
        call_command("charger_abonnements", verbosity=0)
        formule = FormuleAbonnement.objects.get(code="confort")
        abonnement = souscrire(client=self.awa, formule=formule, type_abonne="simple", rythme="annuel", pays_service=self.pays)
        echeance = abonnement.echeances.first()
        marquer_payee(echeance, mode="especes")
        self.assertEqual(len(mail.outbox), 0)
        self.client.force_login(self.awa)
        self.assertEqual(self.client.get(f"/abonnements/{abonnement.numero}/echeances/{echeance.rang}/recu/").status_code, 404)
