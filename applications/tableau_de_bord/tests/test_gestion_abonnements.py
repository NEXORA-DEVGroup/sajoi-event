import io
import tempfile
from datetime import date, timedelta

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from PIL import Image

from applications.abonnements.models import Abonnement, FormuleAbonnement
from applications.abonnements.services import souscrire
from applications.comptes.models import User
from applications.noyau.models import ParametresSite, Pays, Ville, ZoneTarifaire
from applications.notifications.models import JournalMessage
from applications.personnalisation.models import DemandeDecoration, PhotoDecoration


def image():
    tampon = io.BytesIO()
    Image.new("RGB", (4, 4), "blue").save(tampon, "PNG")
    return SimpleUploadedFile("a.png", tampon.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class GestionAbonnementsDecorationsTests(TestCase):
    def setUp(self):
        afrique = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        ZoneTarifaire.objects.create(code="international", nom="Autres continents", devise="CAD")
        self.bf = Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=afrique)
        self.ouaga = Ville.objects.create(pays=self.bf, nom="Ouagadougou", active=True)
        ParametresSite.charger()
        call_command("charger_abonnements", verbosity=0)
        self.proprietaire = User.objects.create_user("p@e.com", "p@e.com", "mdp-secret-1", role="proprietaire")
        self.patissier = User.objects.create_user("pa@e.com", "pa@e.com", "mdp-secret-1", role="patissier")
        self.livreur = User.objects.create_user("l@e.com", "l@e.com", "mdp-secret-1", role="livreur")
        self.cliente = User.objects.create_user("awa@e.com", "awa@e.com", "mdp-secret-1", first_name="Awa", last_name="Traoré")
        self.abonnement = souscrire(client=self.cliente, formule=FormuleAbonnement.objects.get(code="confort"),
                                    type_abonne="simple", rythme="mensuel", pays_service=self.bf)
        self.demande = DemandeDecoration.objects.create(
            nom_client="Issa Sawadogo", telephone="70000000", email="issa@e.com", type_evenement="mariage",
            date_evenement=date.today() + timedelta(days=30), pays=self.bf, ville=self.ouaga,
            adresse_lieu="Salle des fêtes", devise="XOF", longueur_m="12", largeur_m="8", idees="Arche florale",
        )
        PhotoDecoration.objects.create(demande=self.demande, image=image())

    # --- droits ---
    def test_droits_par_role(self):
        attendu = {  # (propriétaire, pâtissier, livreur, client)
            "/gestion/abonnements/": (200, 403, 403, 403),
            "/gestion/decorations/": (200, 200, 403, 403),
        }
        for url, codes in attendu.items():
            for user, code in zip((self.proprietaire, self.patissier, self.livreur, self.cliente), codes):
                self.client.force_login(user)
                self.assertEqual(self.client.get(url).status_code, code, f"{url} pour {user.role}")
        self.client.logout()
        self.assertEqual(self.client.get("/gestion/abonnements/").status_code, 302)

    def test_le_tableau_de_bord_montre_les_chiffres_selon_le_role(self):
        self.client.force_login(self.proprietaire)
        page = self.client.get("/gestion/")
        self.assertContains(page, "Abonnements à activer")
        self.assertContains(page, "Nouvelles demandes sur mesure")
        self.client.force_login(self.patissier)
        page = self.client.get("/gestion/")
        self.assertContains(page, "Nouvelles demandes sur mesure")
        self.assertNotContains(page, "Abonnements à activer")
        self.client.force_login(self.livreur)
        page = self.client.get("/gestion/", follow=True)
        self.assertNotContains(page, "Nouvelles demandes sur mesure")

    # --- abonnements ---
    def test_liste_et_detail_des_abonnements(self):
        self.client.force_login(self.proprietaire)
        liste = self.client.get("/gestion/abonnements/?statut=en_attente")
        self.assertContains(liste, self.abonnement.numero)
        self.assertNotContains(self.client.get("/gestion/abonnements/?statut=actif"), self.abonnement.numero)
        detail = self.client.get(f"/gestion/abonnements/{self.abonnement.numero}/")
        self.assertContains(detail, "Marquer payée")
        self.assertContains(detail, "awa@e.com")

    def test_enregistrer_un_paiement_active_l_abonnement(self):
        self.client.force_login(self.proprietaire)
        url = f"/gestion/abonnements/{self.abonnement.numero}/echeances/1/payer/"
        r = self.client.post(url, {"mode": "Mobile Money", "reference": "MM42"}, follow=True)
        self.assertContains(r, "Échéance 1 enregistrée")
        self.abonnement.refresh_from_db()
        self.assertEqual(self.abonnement.statut, "actif")
        premiere = self.abonnement.echeances.get(rang=1)
        self.assertEqual((premiere.mode_paiement, premiere.reference), ("Mobile Money", "MM42"))
        again = self.client.post(url, {"mode": "Espèces"}, follow=True)
        self.assertContains(again, "déjà payée")
        self.assertEqual(self.abonnement.echeances.filter(statut="payee").count(), 1)

    def test_le_patissier_ne_peut_pas_enregistrer_un_paiement(self):
        self.client.force_login(self.patissier)
        r = self.client.post(f"/gestion/abonnements/{self.abonnement.numero}/echeances/1/payer/", {"mode": "Espèces"})
        self.assertEqual(r.status_code, 403)
        self.abonnement.refresh_from_db()
        self.assertEqual(self.abonnement.statut, "en_attente")

    def test_mode_de_paiement_obligatoire(self):
        self.client.force_login(self.proprietaire)
        r = self.client.post(f"/gestion/abonnements/{self.abonnement.numero}/echeances/1/payer/", {}, follow=True)
        self.assertContains(r, "Choisissez le mode de paiement")
        self.assertEqual(Abonnement.objects.get().statut, "en_attente")

    # --- demandes de décoration ---
    def test_liste_et_detail_avec_photos(self):
        self.client.force_login(self.patissier)
        self.assertContains(self.client.get("/gestion/decorations/?statut=nouvelle"), self.demande.numero)
        detail = self.client.get(f"/gestion/decorations/{self.demande.numero}/")
        self.assertContains(detail, "Arche florale")
        self.assertContains(detail, "12,00 m x 8,00 m")
        self.assertContains(detail, "/media/decorations/")

    def test_mise_a_jour_du_suivi(self):
        self.client.force_login(self.patissier)
        r = self.client.post(f"/gestion/decorations/{self.demande.numero}/",
                             {"statut": "en_etude", "devis_montant": "", "note_interne": "Voir le lieu mardi"}, follow=True)
        self.assertContains(r, "Modifications enregistrées")
        self.demande.refresh_from_db()
        self.assertEqual((self.demande.statut, self.demande.note_interne), ("en_etude", "Voir le lieu mardi"))
        self.assertEqual(len(mail.outbox), 0)

    def test_envoi_du_devis_par_email(self):
        self.client.force_login(self.proprietaire)
        r = self.client.post(f"/gestion/decorations/{self.demande.numero}/",
                             {"statut": "en_etude", "devis_montant": "150000", "note_interne": "", "prevenir_client": "on"},
                             follow=True)
        self.assertContains(r, "Devis envoyé")
        self.demande.refresh_from_db()
        self.assertEqual(self.demande.statut, "devis_envoye")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["issa@e.com"])
        self.assertIn("150000 XOF", mail.outbox[0].body)
        self.assertEqual(JournalMessage.objects.filter(evenement="devis_decoration", statut="envoye").count(), 1)

    def test_devis_sans_montant_refuse(self):
        self.client.force_login(self.proprietaire)
        r = self.client.post(f"/gestion/decorations/{self.demande.numero}/",
                             {"statut": "en_etude", "devis_montant": "", "note_interne": "", "prevenir_client": "on"})
        self.assertContains(r, "Indiquez le montant du devis")
        self.assertEqual(len(mail.outbox), 0)