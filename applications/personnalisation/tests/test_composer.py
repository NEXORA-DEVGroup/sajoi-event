import io
import tempfile
from datetime import date
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image

from applications.commandes.models import Commande
from applications.noyau.models import ParametresSite, Pays, Ville, ZoneTarifaire
from applications.paiements.models import MoyenPaiement
from applications.personnalisation.models import OptionGateau
from applications.tarifs.models import ArticleTarifaire, Tarif


def petite_image(nom="modele.png"):
    tampon = io.BytesIO()
    Image.new("RGB", (4, 4), "pink").save(tampon, "PNG")
    return SimpleUploadedFile(nom, tampon.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class ComposerGateauTests(TestCase):
    def setUp(self):
        self.afrique = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        self.intl = ZoneTarifaire.objects.create(code="international", nom="Autres", devise="CAD")
        bf = Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=self.afrique)
        Pays.objects.create(nom="Canada", code_iso="CA", continent="amerique_nord", zone_tarifaire=self.intl)
        self.ouaga = Ville.objects.create(pays=bf, nom="Ouagadougou", active=True)
        ParametresSite.charger()
        MoyenPaiement.objects.create(code="livraison", actif=True)
        d = date(2026, 1, 1)
        for code, montant in [("gateau_part", "1500"), ("gateau_etage_supp", "5000")]:
            art = ArticleTarifaire.objects.create(code=code, nom=code)
            Tarif.objects.create(article=art, zone=self.afrique, montant=Decimal(montant), date_effet=d)
        self.vanille = OptionGateau.objects.create(type="gout", nom="Vanille", ordre=1)
        self.chocolat = OptionGateau.objects.create(type="gout", nom="Chocolat", ordre=2)

    def _donnees(self, **kw):
        base = {"nb_parts": 20, "nb_etages": 2, "gout": self.vanille.pk, "nom_sur_gateau": "Awa"}
        base.update(kw)
        return base

    def test_la_page_propose_les_gouts(self):
        r = self.client.get("/gateau/")
        self.assertContains(r, "Vanille")
        self.assertContains(r, "Chocolat")
        self.assertNotContains(r, "Garniture")  # aucune garniture créée : le champ n'apparaît pas

    def test_devis_en_direct(self):
        r = self.client.get("/gateau/prix/", self._donnees())
        self.assertEqual(r.context["devis"]["total"], Decimal("35000"))  # 20 x 1500 + 5000

    def test_devis_incomplet(self):
        r = self.client.get("/gateau/prix/", {"nb_parts": 20})
        self.assertIsNone(r.context["devis"])
        self.assertContains(r, "Complétez")

    def test_prix_absent_pour_un_pays(self):
        self.client.post("/pays/", {"pays": "CA", "next": "/gateau/"})
        r = self.client.get("/gateau/prix/", self._donnees())
        self.assertIsNone(r.context["devis"])
        self.assertContains(r, "pas encore défini")

    def test_ajout_au_panier_avec_modele_puis_commande(self):
        r = self.client.post("/gateau/", {**self._donnees(), "modele": petite_image()})
        self.assertRedirects(r, "/panier/")
        ligne = self.client.session["panier"][0]
        self.assertTrue(ligne["details"]["modele"].startswith("modeles/"))
        self.assertEqual(ligne["details"]["nom_sur_gateau"], "Awa")
        self.client.post("/commande/", {
            "nom_client": "Awa", "telephone": "70000000", "ville": self.ouaga.pk,
            "adresse_livraison": "Somgandé", "mode_paiement": "livraison",
        })
        commande = Commande.objects.get()
        self.assertEqual(commande.total, Decimal("35000"))
        self.assertEqual(commande.lignes.get().details["nom_sur_gateau"], "Awa")

    def test_fichier_non_image_refuse(self):
        faux = SimpleUploadedFile("virus.png", b"pas une image", content_type="image/png")
        r = self.client.post("/gateau/", {**self._donnees(), "modele": faux})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(self.client.session.get("panier"))