import io
import tempfile
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image

from applications.catalogue.models import Categorie, Produit
from applications.commandes.models import Commande
from applications.noyau.models import ParametresSite, Pays, Ville, ZoneTarifaire
from applications.paiements.models import MoyenPaiement
from applications.tarifs.models import Tarif


def image(nom="modele.png"):
    tampon = io.BytesIO()
    Image.new("RGB", (4, 4), "pink").save(tampon, "PNG")
    return SimpleUploadedFile(nom, tampon.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class ProduitPersonnaliseTests(TestCase):
    def setUp(self):
        afrique = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        bf = Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=afrique)
        self.ouaga = Ville.objects.create(pays=bf, nom="Ouagadougou", active=True)
        ParametresSite.charger()
        MoyenPaiement.objects.create(code="livraison", actif=True)
        cat = Categorie.objects.create(nom="Pâtisserie", slug="patisserie")
        d = date(2026, 1, 1)
        self.muffins = Produit.objects.create(categorie=cat, nom="Muffins", slug="muffins", personnalisable=True)
        self.velo = Produit.objects.create(categorie=cat, nom="Vélo", slug="velo")
        self.sans_prix = Produit.objects.create(categorie=cat, nom="Biscuits", slug="biscuits", personnalisable=True)
        Tarif.objects.create(article=self.muffins.article_tarifaire, zone=afrique, montant=Decimal("500"), date_effet=d)
        Tarif.objects.create(article=self.velo.article_tarifaire, zone=afrique, montant=Decimal("85000"), date_effet=d)

    def test_la_fiche_propose_le_formulaire_de_personnalisation(self):
        r = self.client.get("/catalogue/produit/muffins/")
        self.assertContains(r, "Nom à inscrire")
        self.assertContains(r, "Modèle ou photo")

    def test_sans_prix_pas_de_formulaire(self):
        r = self.client.get("/catalogue/produit/biscuits/")
        self.assertNotContains(r, "Nom à inscrire")

    def test_lignes_personnalisees_separees(self):
        self.client.post("/catalogue/produit/muffins/", {"quantite": 12, "nom_a_inscrire": "Awa", "modele": image()})
        self.client.post("/catalogue/produit/muffins/", {"quantite": 6, "nom_a_inscrire": "Issa"})
        lignes = self.client.session["panier"]
        self.assertEqual(len(lignes), 2)
        self.assertEqual(lignes[0]["details"]["nom_a_inscrire"], "Awa")
        self.assertTrue(lignes[0]["details"]["modele"].startswith("modeles/"))
        self.assertContains(self.client.get("/panier/"), "Awa")

    def test_produit_simple_fusionne_toujours(self):
        self.client.post(f"/panier/ajouter/{self.velo.pk}/", {"quantite": 1})
        self.client.post(f"/panier/ajouter/{self.velo.pk}/", {"quantite": 2})
        lignes = self.client.session["panier"]
        self.assertEqual(len(lignes), 1)
        self.assertEqual(lignes[0]["quantite"], 3)

    def test_fichier_non_image_refuse(self):
        faux = SimpleUploadedFile("x.png", b"pas une image", content_type="image/png")
        r = self.client.post("/catalogue/produit/muffins/", {"quantite": 6, "modele": faux})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(self.client.session.get("panier"))

    def test_la_commande_garde_le_nom_et_le_modele_visible_dans_l_admin(self):
        self.client.post("/catalogue/produit/muffins/", {"quantite": 12, "nom_a_inscrire": "Awa", "modele": image()})
        self.client.post("/commande/", {
            "nom_client": "Awa", "telephone": "70000000", "ville": self.ouaga.pk,
            "adresse_livraison": "Somgandé", "mode_paiement": "livraison",
        })
        commande = Commande.objects.get()
        self.assertEqual(commande.total, Decimal("6000"))  # 12 x 500
        self.assertEqual(commande.lignes.get().details["nom_a_inscrire"], "Awa")
        get_user_model().objects.create_superuser("chef", "chef@example.com", "motdepasse")
        self.client.login(username="chef", password="motdepasse")
        r = self.client.get(f"/admin/commandes/commande/{commande.pk}/change/")
        self.assertContains(r, "Ouvrir le modèle")