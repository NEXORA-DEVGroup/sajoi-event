from datetime import date
from decimal import Decimal

from django.core import mail
from django.core.management import call_command
from django.test import TestCase

from applications.catalogue.models import Categorie, Produit
from applications.commandes.services import creer_commande
from applications.noyau.models import Pays, Ville, ZoneTarifaire
from applications.notifications.models import JournalMessage, MessageModele
from applications.notifications.services import remplir
from applications.tarifs.models import Tarif


class NotificationTests(TestCase):
    def setUp(self):
        zone = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        self.pays = Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=zone)
        self.ville = Ville.objects.create(pays=self.pays, nom="Ouagadougou", active=True)
        self.produit = Produit.objects.create(categorie=Categorie.objects.create(nom="S", slug="s"), nom="Vélo", slug="velo")
        Tarif.objects.create(article=self.produit.article_tarifaire, zone=zone, montant=Decimal("85000"), date_effet=date(2026, 1, 1))
        call_command("charger_messages", verbosity=0)

    def _commande(self, email="awa@example.com", telephone=""):
        return creer_commande(
            client=None, nom_client="Awa Traoré", email=email, telephone=telephone,
            pays_livraison=self.pays, ville_livraison=self.ville, adresse_livraison="Somgandé",
            mode_paiement="livraison",
            lignes=[{"type": "produit", "produit": self.produit, "quantite": 1}],
        )

    def test_remplir_garde_les_mots_inconnus(self):
        self.assertEqual(remplir("Bonjour {prenom} {inconnu}", {"prenom": "Awa"}), "Bonjour Awa {inconnu}")

    def test_email_a_la_creation_et_a_chaque_etape(self):
        with self.captureOnCommitCallbacks(execute=True):
            c = self._commande()
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(c.numero, mail.outbox[0].subject)
        self.assertIn("Awa", mail.outbox[0].body)
        with self.captureOnCommitCallbacks(execute=True):
            c.changer_statut("en_preparation")
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(JournalMessage.objects.filter(statut="envoye").count(), 2)

    def test_pas_d_email_ignore_sans_erreur(self):
        with self.captureOnCommitCallbacks(execute=True):
            self._commande(email="")
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(JournalMessage.objects.filter(statut="ignore").count(), 1)

    def test_whatsapp_actif_mais_non_branche_nest_pas_bloquant(self):
        MessageModele.objects.filter(canal="whatsapp").update(actif=True)
        with self.captureOnCommitCallbacks(execute=True):
            c = self._commande(telephone="+22670000000")
        self.assertEqual(c.statut, "recue")
        self.assertEqual(JournalMessage.objects.filter(canal="whatsapp", statut="echoue").count(), 1)
        self.assertEqual(len(mail.outbox), 1)