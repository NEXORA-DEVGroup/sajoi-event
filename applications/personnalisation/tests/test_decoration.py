import io
import tempfile
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image

from applications.noyau.models import ParametresSite, Pays, Ville, ZoneTarifaire
from applications.notifications.models import JournalMessage
from applications.personnalisation.models import DemandeDecoration


def image(nom):
    tampon = io.BytesIO()
    Image.new("RGB", (4, 4), "blue").save(tampon, "PNG")
    return SimpleUploadedFile(nom, tampon.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class DecorationTests(TestCase):
    def setUp(self):
        afrique = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        bf = Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=afrique)
        self.ouaga = Ville.objects.create(pays=bf, nom="Ouagadougou", active=True)
        self.bobo = Ville.objects.create(pays=bf, nom="Bobo-Dioulasso", active=False)
        site = ParametresSite.charger()
        site.email_contact = "equipe@example.com"
        site.save()

    def _donnees(self, **kw):
        base = {
            "nom_client": "Awa Traoré", "telephone": "70000000", "email": "awa@example.com",
            "type_evenement": "mariage", "date_evenement": (date.today() + timedelta(days=30)).isoformat(),
            "ville": self.ouaga.pk, "adresse_lieu": "Salle des fêtes, Somgandé",
            "longueur_m": "12", "largeur_m": "8", "hauteur_m": "3", "style": "elegant",
            "couleurs": "Violet et blanc", "idees": "Arche florale",
        }
        base.update(kw)
        return base

    def test_la_page_s_affiche(self):
        self.assertContains(self.client.get("/decoration/"), "Décorez votre événement")

    def test_demande_complete_avec_photos_et_emails(self):
        with self.captureOnCommitCallbacks(execute=True):
            r = self.client.post("/decoration/", {**self._donnees(), "photos": [image("a.png"), image("b.png")]})
        demande = DemandeDecoration.objects.get()
        self.assertRedirects(r, f"/decoration/confirmation/{demande.numero}/")
        self.assertEqual(demande.numero, f"DEC-{demande.pk:05d}")
        self.assertEqual(demande.photos.count(), 2)
        self.assertEqual(demande.devise, "XOF")
        destinataires = sorted(m.to[0] for m in mail.outbox)
        self.assertEqual(destinataires, ["awa@example.com", "equipe@example.com"])
        self.assertEqual(JournalMessage.objects.filter(evenement="demande_decoration", statut="envoye").count(), 2)
        self.assertContains(self.client.get(f"/decoration/confirmation/{demande.numero}/"), demande.numero)

    def test_trop_de_photos(self):
        photos = [image(f"{i}.png") for i in range(6)]
        r = self.client.post("/decoration/", {**self._donnees(), "photos": photos})
        self.assertContains(r, "5 photos au maximum")
        self.assertEqual(DemandeDecoration.objects.count(), 0)

    def test_date_passee_refusee(self):
        r = self.client.post("/decoration/", self._donnees(date_evenement="2020-01-01"))
        self.assertContains(r, "doit être à venir")
        self.assertEqual(DemandeDecoration.objects.count(), 0)

    def test_fichier_non_image_et_ville_inactive_refuses(self):
        faux = SimpleUploadedFile("x.png", b"pas une image", content_type="image/png")
        self.client.post("/decoration/", {**self._donnees(), "photos": [faux]})
        self.client.post("/decoration/", self._donnees(ville=self.bobo.pk))
        self.assertEqual(DemandeDecoration.objects.count(), 0)

    def test_confirmation_reservee_a_son_auteur(self):
        self.client.post("/decoration/", self._donnees())
        demande = DemandeDecoration.objects.get()
        self.assertRedirects(self.client_class().get(f"/decoration/confirmation/{demande.numero}/"), "/")

    def test_admin_affiche_la_demande(self):
        self.client.post("/decoration/", {**self._donnees(), "photos": [image("a.png")]})
        demande = DemandeDecoration.objects.get()
        get_user_model().objects.create_superuser("chef", "chef@example.com", "motdepasse")
        self.client.login(username="chef", password="motdepasse")
        self.assertEqual(self.client.get("/admin/personnalisation/demandedecoration/").status_code, 200)
        self.assertEqual(self.client.get(f"/admin/personnalisation/demandedecoration/{demande.pk}/change/").status_code, 200)