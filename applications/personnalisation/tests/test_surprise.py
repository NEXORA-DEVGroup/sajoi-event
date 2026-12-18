import tempfile
from datetime import date, timedelta

from django.core import mail
from django.test import TestCase, override_settings

from applications.catalogue.models import Categorie
from applications.comptes.models import User
from applications.personnalisation.models import DemandeDecoration

from .test_decoration import DecorationTests, image


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class SurpriseSurMesureTests(TestCase):
    setUp = DecorationTests.setUp

    def _donnees(self, **kw):
        base = {
            "nom_client": "Awa Traoré", "telephone": "70000000", "email": "awa@example.com",
            "destinataire": "Moussa", "type_evenement": "anniversaire",
            "date_evenement": (date.today() + timedelta(days=15)).isoformat(),
            "ville": self.ouaga.pk, "adresse_lieu": "Secteur 15, Ouagadougou",
            "couleurs": "Rouge et or", "idees": "Un panier de cadeaux avec des ballons et un gâteau",
        }
        base.update(kw)
        return base

    def test_la_page_s_affiche_sans_les_questions_de_decoration(self):
        page = self.client.get("/surprise/")
        self.assertContains(page, "Une surprise sur mesure")
        self.assertContains(page, "Pour qui est la surprise")
        self.assertNotContains(page, "Longueur (m)")
        self.assertNotContains(page, "Style souhaité")

    def test_demande_de_surprise_enregistree_et_emails_envoyes(self):
        with self.captureOnCommitCallbacks(execute=True):
            r = self.client.post("/surprise/", {**self._donnees(), "photos": [image("a.png")]})
        demande = DemandeDecoration.objects.get()
        self.assertRedirects(r, f"/decoration/confirmation/{demande.numero}/")
        self.assertEqual(demande.genre, "surprise")
        self.assertEqual(demande.numero, f"SUR-{demande.pk:05d}")
        self.assertEqual(demande.destinataire, "Moussa")
        self.assertEqual(demande.photos.count(), 1)
        sujets = sorted(m.subject for m in mail.outbox)
        self.assertTrue(all("surprise" in s for s in sujets), sujets)
        self.assertEqual(sorted(m.to[0] for m in mail.outbox), ["awa@example.com", "equipe@example.com"])
        page = self.client.get(f"/decoration/confirmation/{demande.numero}/")
        self.assertContains(page, "Surprise sur mesure pour Moussa")

    def test_date_passee_refusee(self):
        r = self.client.post("/surprise/", self._donnees(date_evenement="2020-01-01"))
        self.assertContains(r, "doit être à venir")
        self.assertEqual(DemandeDecoration.objects.count(), 0)

    def test_la_page_de_la_categorie_surprise_propose_le_sur_mesure(self):
        Categorie.objects.create(nom="Surprise", slug="surprise", active=True)
        self.assertContains(self.client.get("/catalogue/surprise/"), "Demander une surprise sur mesure")

    def test_une_demande_de_decoration_reste_une_decoration(self):
        self.client.post("/decoration/", {
            "nom_client": "Awa", "telephone": "70000000", "type_evenement": "mariage",
            "date_evenement": (date.today() + timedelta(days=30)).isoformat(), "ville": self.ouaga.pk,
            "adresse_lieu": "Salle", "idees": "Arche",
        })
        demande = DemandeDecoration.objects.get()
        self.assertEqual((demande.genre, demande.numero[:4]), ("decoration", "DEC-"))

    def test_l_equipe_voit_et_filtre_les_surprises(self):
        self.client.post("/surprise/", self._donnees())
        demande = DemandeDecoration.objects.get()
        proprio = User.objects.create_user("p@e.com", "p@e.com", "mdp-secret-1", role="proprietaire")
        self.client.force_login(proprio)
        liste = self.client.get("/gestion/decorations/?genre=surprise")
        self.assertContains(liste, demande.numero)
        self.assertNotContains(self.client.get("/gestion/decorations/?genre=decoration"), demande.numero)
        detail = self.client.get(f"/gestion/decorations/{demande.numero}/")
        self.assertContains(detail, "Pour : <strong>Moussa</strong>")
        self.assertNotContains(detail, "L'espace")

    def test_le_devis_d_une_surprise_est_envoye_au_client(self):
        self.client.post("/surprise/", self._donnees())
        demande = DemandeDecoration.objects.get()
        proprio = User.objects.create_user("p@e.com", "p@e.com", "mdp-secret-1", role="proprietaire")
        self.client.force_login(proprio)
        mail.outbox.clear()
        self.client.post(f"/gestion/decorations/{demande.numero}/", {
            "statut": "en_etude", "devis_montant": "35000", "note_interne": "", "prevenir_client": "on",
        })
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("devis de surprise", mail.outbox[0].subject)
        self.assertIn("votre surprise", mail.outbox[0].body)
