from datetime import date
from decimal import Decimal

from django.http import HttpRequest
from django.test import TestCase

from applications.catalogue.models import Categorie, Produit
from applications.noyau import views
from applications.noyau.models import ParametresSite, Pays, ZoneTarifaire
from applications.tarifs.models import Tarif


class PagesDuSiteTests(TestCase):
    def setUp(self):
        afrique = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=afrique)
        self.site = ParametresSite.charger()
        self.cat = Categorie.objects.create(nom="Surprise", slug="surprise", description="Cadeaux")
        self.velo = Produit.objects.create(categorie=self.cat, nom="Vélo", slug="velo", description="Un beau vélo")
        Tarif.objects.create(article=self.velo.article_tarifaire, zone=afrique, montant=Decimal("85000"), date_effet=date(2026, 1, 1))

    def test_pages_legales_accessibles(self):
        for url in ("/mentions-legales/", "/conditions-de-vente/", "/confidentialite/", "/contact/"):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            self.assertContains(r, "<title>")

    def test_champs_vides_marques_a_completer(self):
        r = self.client.get("/mentions-legales/")
        self.assertContains(r, "[À COMPLÉTER]")

    def test_informations_legales_affichees_quand_remplies(self):
        self.site.raison_sociale = "SAJOI Event SARL"
        self.site.numero_registre = "BF-OUA-2026-B-0001"
        self.site.save()
        r = self.client.get("/mentions-legales/")
        self.assertContains(r, "SAJOI Event SARL")
        self.assertContains(r, "BF-OUA-2026-B-0001")

    def test_contact_affiche_les_telephones(self):
        self.site.telephone_burkina = "+226 70 00 00 00"
        self.site.save()
        self.assertContains(self.client.get("/contact/"), "+226 70 00 00 00")

    def test_pied_de_page_contient_les_liens_legaux(self):
        r = self.client.get("/")
        for url in ("/mentions-legales/", "/conditions-de-vente/", "/confidentialite/", "/contact/"):
            self.assertContains(r, f'href="{url}"')

    def test_menu_repliable_present(self):
        r = self.client.get("/")
        self.assertContains(r, 'class="burger"')
        self.assertContains(r, 'aria-controls="menu-principal"')
        self.assertContains(r, "css/mobile.css")

    def test_titres_et_descriptions(self):
        r = self.client.get("/")
        self.assertContains(r, "<title>SAJOI Event | Gâteaux, décoration et surprises</title>")
        self.assertContains(r, '<meta name="description"')
        r = self.client.get("/catalogue/produit/velo/")
        self.assertContains(r, '<meta name="description" content="Un beau vélo">')
        self.assertContains(r, '<link rel="canonical" href="http://testserver/catalogue/produit/velo/">')

    def test_page_404_personnalisee(self):
        r = self.client.get("/page-qui-n-existe-pas/")
        self.assertEqual(r.status_code, 404)
        self.assertContains(r, "Cette page est introuvable", status_code=404)
        self.assertContains(r, "Retour à l'accueil", status_code=404)

    def test_page_500_autonome(self):
        r = views.erreur_serveur(HttpRequest())
        self.assertEqual(r.status_code, 500)
        self.assertIn("Un problème est survenu", r.content.decode())

    def test_robots_et_sitemap(self):
        r = self.client.get("/robots.txt")
        self.assertContains(r, "Disallow: /gestion/")
        self.assertContains(r, "Sitemap: http://testserver/sitemap.xml")
        r = self.client.get("/sitemap.xml")
        self.assertEqual(r["Content-Type"], "application/xml")
        self.assertContains(r, "http://testserver/catalogue/produit/velo/")
        self.assertContains(r, "http://testserver/mentions-legales/")
        Produit.objects.filter(pk=self.velo.pk).update(actif=False)
        self.assertNotContains(self.client.get("/sitemap.xml"), "produit/velo")


class ContactFormulaireTests(TestCase):
    donnees = {"nom": "Awa", "email": "awa@example.com", "sujet": "Devis", "message": "Bonjour", "site_web": ""}

    def test_envoi_ok(self):
        from django.core import mail
        ParametresSite.charger()
        r = self.client.post("/contact/", self.donnees)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].reply_to, ["awa@example.com"])

    def test_robot_ignore(self):
        from django.core import mail
        self.client.post("/contact/", {**self.donnees, "site_web": "x"})
        self.assertEqual(len(mail.outbox), 0)

    def test_deuxieme_envoi_rapproche_ignore(self):
        from django.core import mail
        self.client.post("/contact/", self.donnees)
        self.client.post("/contact/", self.donnees)
        self.assertEqual(len(mail.outbox), 1)

    def test_formulaire_invalide(self):
        r = self.client.post("/contact/", {**self.donnees, "email": "x"})
        self.assertEqual(r.status_code, 200)


class CommanderUnModeleTests(TestCase):
    def setUp(self):
        zone = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=zone)
        cat = Categorie.objects.create(nom="Pâtisserie", slug="patisserie")
        self.sans_prix = Produit.objects.create(categorie=cat, nom="Muffins", slug="muffins")
        self.avec_prix = Produit.objects.create(categorie=cat, nom="Biscuits", slug="biscuits")
        Tarif.objects.create(article=self.avec_prix.article_tarifaire, zone=zone, montant=Decimal("3000"), date_effet=date(2026, 1, 1))

    def test_produit_sans_prix_a_un_bouton_qui_mene_au_contact(self):
        r = self.client.get("/catalogue/produit/muffins/")
        self.assertContains(r, "Commander ce modèle")
        self.assertContains(r, "/contact/?produit=muffins")

    def test_produit_avec_prix_a_le_bouton_commander(self):
        r = self.client.get("/catalogue/produit/biscuits/")
        self.assertContains(r, "Commander ce modèle")
        self.assertNotContains(r, "/contact/?produit=")

    def test_le_contact_est_prerempli(self):
        r = self.client.get("/contact/?produit=muffins")
        self.assertContains(r, "Commande : Muffins")
        self.assertContains(r, "Muffins")


class DiaporamaAccueilTests(TestCase):
    def setUp(self):
        # La migration 0006 charge les diapositives par défaut : on part d'un diaporama vide.
        from applications.noyau.models import DiapositiveAccueil
        DiapositiveAccueil.objects.all().delete()
        zone = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=zone)

    def test_sans_diapositive_l_accueil_garde_la_banniere_simple(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, "diaporama")

    def test_les_diapositives_actives_defilent_dans_l_ordre(self):
        from applications.noyau.models import DiapositiveAccueil
        DiapositiveAccueil.objects.create(image="accueil/b.jpg", legende="Voiture surprise", ordre=2)
        DiapositiveAccueil.objects.create(image="accueil/a.jpg", legende="Gâteau de mariage", ordre=1)
        DiapositiveAccueil.objects.create(image="accueil/c.jpg", legende="Cachée", ordre=3, active=False)
        r = self.client.get("/")
        self.assertContains(r, 'data-delai="3000"')
        html = r.content.decode()
        self.assertLess(html.index("Gâteau de mariage"), html.index("Voiture surprise"))
        self.assertNotContains(r, "Cachée")
        self.assertContains(r, "Image suivante")

    def test_une_seule_image_n_affiche_pas_les_commandes(self):
        from applications.noyau.models import DiapositiveAccueil
        DiapositiveAccueil.objects.create(image="accueil/a.jpg", legende="Seule")
        self.assertNotContains(self.client.get("/"), "Image suivante")


class ChargerDiapositivesTests(TestCase):
    def setUp(self):
        from applications.noyau.models import DiapositiveAccueil
        DiapositiveAccueil.objects.all().delete()

    def test_la_commande_ajoute_les_images_presentes_et_se_relance_sans_doublon(self):
        import tempfile
        from pathlib import Path

        from django.core.management import call_command
        from django.test import override_settings

        from applications.noyau.models import DiapositiveAccueil

        with tempfile.TemporaryDirectory() as racine:
            (Path(racine) / "accueil").mkdir()
            (Path(racine) / "accueil" / "01-gateau-violet-roses.jpg").write_bytes(b"x")
            with override_settings(MEDIA_ROOT=racine):
                call_command("charger_diapositives", verbosity=0)
                call_command("charger_diapositives", verbosity=0)
        self.assertEqual(DiapositiveAccueil.objects.count(), 1)
        self.assertEqual(DiapositiveAccueil.objects.get().legende, "Gâteau violet aux roses")


class WhatsAppTests(TestCase):
    def setUp(self):
        afrique = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=afrique)
        categorie = Categorie.objects.create(nom="Pâtisserie", slug="patisserie")
        self.produit = Produit.objects.create(categorie=categorie, nom="Muffins", slug="muffins")

    def _numero(self, valeur):
        fiche = ParametresSite.charger()
        fiche.whatsapp = valeur
        fiche.save()

    def test_sans_numero_aucun_bouton(self):
        self.assertNotContains(self.client.get("/"), "wa.me")
        self.assertNotContains(self.client.get("/catalogue/produit/muffins/"), "wa.me")

    def test_le_bouton_flottant_apparait_avec_le_numero_nettoye(self):
        self._numero("+226 70 00 00 00")
        r = self.client.get("/")
        self.assertContains(r, "https://wa.me/22670000000?text=")
        self.assertContains(r, "whatsapp-flottant")

    def test_la_fiche_produit_prerempli_le_nom_du_modele(self):
        self._numero("+226 70 00 00 00")
        r = self.client.get("/catalogue/produit/muffins/")
        self.assertContains(r, "Commander sur WhatsApp")
        self.assertContains(r, "Muffins")
        self.assertContains(r, "wa.me/22670000000?text=Bonjour%2C%20je%20voudrais%20commander%20ce%20mod%C3%A8le%20%3A%20Muffins")

    def test_la_page_contact_affiche_le_numero(self):
        self._numero("+226 70 00 00 00")
        self.assertContains(self.client.get("/contact/"), "+226 70 00 00 00")
