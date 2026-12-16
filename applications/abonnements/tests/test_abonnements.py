from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from applications.abonnements.models import Abonnement, Echeance, FormuleAbonnement, ReglagesAbonnements
from applications.abonnements.services import (
    ajouter_mois, envoyer_rappels, marquer_payee, marquer_retards, souscrire,
)
from applications.noyau.models import ParametresSite, Pays, ZoneTarifaire
from applications.notifications.models import JournalMessage

User = get_user_model()


class AbonnementsTests(TestCase):
    def setUp(self):
        afrique = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        intl = ZoneTarifaire.objects.create(code="international", nom="Autres continents", devise="CAD")
        self.bf = Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=afrique)
        self.ca = Pays.objects.create(nom="Canada", code_iso="CA", continent="amerique_nord", zone_tarifaire=intl)
        site = ParametresSite.charger()
        site.email_contact = "equipe@example.com"
        site.telephone_burkina = "(+226) 04 42 32 32"
        site.save()
        call_command("charger_abonnements", verbosity=0)
        self.confort = FormuleAbonnement.objects.get(code="confort")
        self.awa = User.objects.create_user("awa@example.com", "awa@example.com", "mdp-secret-1",
                                            first_name="Awa", last_name="Traoré")

    def _souscrire(self, **kw):
        base = dict(client=self.awa, formule=self.confort, type_abonne="simple", rythme="annuel", pays_service=self.bf)
        base.update(kw)
        return souscrire(**base)

    # --- données de départ et prix ---
    def test_les_formules_et_les_prix_du_client(self):
        self.assertEqual(FormuleAbonnement.objects.count(), 3)
        self.assertEqual(FormuleAbonnement.objects.get(code="premium").avantages.count(), 11)
        self.assertEqual(self._souscrire().montant_echeance, Decimal("5000"))  # Confort, annuel, Afrique
        awa2 = User.objects.create_user("b@e.com", "b@e.com", "mdp-secret-1")
        canada = souscrire(client=awa2, formule=self.confort, type_abonne="simple", rythme="mensuel", pays_service=self.ca)
        self.assertEqual((canada.montant_echeance, canada.devise), (Decimal("11"), "CAD"))

    def test_la_commande_de_chargement_ne_cree_pas_de_doublons(self):
        call_command("charger_abonnements", verbosity=0)
        self.assertEqual(FormuleAbonnement.objects.get(code="essentielle").avantages.count(), 4)

    # --- souscription ---
    def test_annuel_une_echeance_mensuel_douze(self):
        annuel = self._souscrire()
        self.assertEqual(annuel.echeances.count(), 1)
        self.assertEqual(annuel.statut, "en_attente")
        annuel.statut = "annule"
        annuel.save()
        mensuel = self._souscrire(rythme="mensuel")
        self.assertEqual(mensuel.echeances.count(), 12)
        self.assertEqual(mensuel.montant_echeance, Decimal("500"))
        dates = list(mensuel.echeances.values_list("date_echeance", flat=True))
        self.assertEqual(len(set(dates)), 12)

    def test_un_seul_abonnement_en_cours(self):
        self._souscrire()
        with self.assertRaisesMessage(ValueError, "déjà un abonnement"):
            self._souscrire()

    def test_prix_absent_pour_la_zone(self):
        # le prix partenaire en dollars n'a pas été communiqué
        ReglagesAbonnements.objects.update_or_create(pk=1, defaults={"programme_partenaire_actif": True})
        with self.assertRaisesMessage(ValueError, "pas encore disponible"):
            self._souscrire(type_abonne="partenaire", pays_service=self.ca)

    def test_programme_partenaire_ferme_puis_ouvert_avec_quota(self):
        with self.assertRaisesMessage(ValueError, "pas encore ouvert"):
            self._souscrire(type_abonne="partenaire")
        ReglagesAbonnements.objects.update_or_create(pk=1, defaults={"programme_partenaire_actif": True})
        partenaire = self._souscrire(type_abonne="partenaire", rythme="annuel")
        self.assertEqual(partenaire.rythme, "mensuel")  # la cotisation partenaire est mensuelle
        self.assertEqual(partenaire.montant_echeance, Decimal("1000"))
        FormuleAbonnement.objects.filter(pk=self.confort.pk).update(quota_partenaires=1)
        self.confort.refresh_from_db()
        autre = User.objects.create_user("c@e.com", "c@e.com", "mdp-secret-1")
        with self.assertRaisesMessage(ValueError, "toutes prises"):
            souscrire(client=autre, formule=self.confort, type_abonne="partenaire", rythme="mensuel", pays_service=self.bf)

    def test_emails_a_la_souscription(self):
        with self.captureOnCommitCallbacks(execute=True):
            abonnement = self._souscrire()
        self.assertEqual(sorted(m.to[0] for m in mail.outbox), ["awa@example.com", "equipe@example.com"])
        self.assertIn(abonnement.numero, mail.outbox[0].subject)
        self.assertEqual(JournalMessage.objects.filter(evenement="abonnement_enregistre", statut="envoye").count(), 2)

    # --- paiement, activation, retards ---
    def test_premier_paiement_active_et_recale_les_echeances(self):
        abonnement = self._souscrire(rythme="mensuel")
        premiere = abonnement.echeances.get(rang=1)
        with self.captureOnCommitCallbacks(execute=True):
            marquer_payee(premiere, mode="Mobile Money", reference="MM123")
        abonnement.refresh_from_db()
        self.assertEqual(abonnement.statut, "actif")
        self.assertEqual(abonnement.date_debut, timezone.localdate())
        self.assertEqual(abonnement.date_fin, ajouter_mois(abonnement.date_debut, 12))
        self.assertEqual(abonnement.echeances.get(rang=3).date_echeance, ajouter_mois(abonnement.date_debut, 2))
        self.assertTrue(any("est actif" in m.subject for m in mail.outbox))
        marquer_payee(premiere)  # payer deux fois ne change rien
        self.assertEqual(abonnement.echeances.filter(statut="payee").count(), 1)

    def test_retard_suspend_puis_le_paiement_reactive(self):
        abonnement = self._souscrire(rythme="mensuel")
        marquer_payee(abonnement.echeances.get(rang=1))
        deuxieme = abonnement.echeances.get(rang=2)
        retards, suspendus, _ = marquer_retards(aujourdhui=deuxieme.date_echeance + timedelta(days=1), jours_de_grace=0)
        self.assertEqual((retards, suspendus), (1, 1))
        abonnement.refresh_from_db()
        self.assertEqual(abonnement.statut, "suspendu")
        marquer_payee(deuxieme)
        abonnement.refresh_from_db()
        self.assertEqual(abonnement.statut, "actif")

    def test_jours_de_grace(self):
        abonnement = self._souscrire(rythme="mensuel")
        marquer_payee(abonnement.echeances.get(rang=1))
        deuxieme = abonnement.echeances.get(rang=2)
        jour = deuxieme.date_echeance + timedelta(days=3)
        self.assertEqual(marquer_retards(aujourdhui=jour, jours_de_grace=5)[:2], (0, 0))
        self.assertEqual(marquer_retards(aujourdhui=jour, jours_de_grace=2)[:2], (1, 1))

    def test_abonnement_attente_jamais_suspendu_et_fin_de_periode(self):
        en_attente = self._souscrire()
        retards, suspendus, _ = marquer_retards(aujourdhui=date.today() + timedelta(days=90), jours_de_grace=0)
        self.assertEqual((retards, suspendus), (0, 0))
        en_attente.refresh_from_db()
        self.assertEqual(en_attente.statut, "en_attente")
        marquer_payee(en_attente.echeances.get())  # annuel : tout est payé
        _, _, termines = marquer_retards(aujourdhui=date.today() + timedelta(days=400), jours_de_grace=0)
        en_attente.refresh_from_db()
        self.assertEqual((termines, en_attente.statut), (1, "termine"))

    def test_rappels_une_seule_fois(self):
        abonnement = self._souscrire(rythme="mensuel")
        marquer_payee(abonnement.echeances.get(rang=1))
        deuxieme = abonnement.echeances.get(rang=2)
        jour = deuxieme.date_echeance - timedelta(days=2)
        self.assertEqual(envoyer_rappels(jours=3, aujourdhui=jour), 1)
        self.assertEqual(envoyer_rappels(jours=3, aujourdhui=jour), 0)
        self.assertEqual(len(mail.outbox), 1)

    # --- pages ---
    def test_page_des_formules_selon_le_pays(self):
        r = self.client.get("/abonnements/")
        self.assertContains(r, "Essentielle")
        self.assertContains(r, "FCFA par an")
        self.client.post("/pays/", {"pays": "CA", "next": "/abonnements/"})
        self.assertContains(self.client.get("/abonnements/"), "$ CA par an")

    def test_bloc_partenaire_cache_tant_que_le_programme_est_ferme(self):
        self.assertNotContains(self.client.get("/abonnements/"), "Devenir client partenaire")

    def test_bloc_partenaire_visible_quand_le_programme_est_ouvert(self):
        ReglagesAbonnements.objects.update_or_create(pk=1, defaults={"programme_partenaire_actif": True})
        r = self.client.get("/abonnements/")
        self.assertContains(r, "Devenir client partenaire")
        self.assertContains(r, "?type=partenaire")
        self.assertContains(r, "50\xa0000")  # premier palier du CIPS
        # Pays hors Afrique : pas de tarif partenaire, on invite à choisir un pays africain.
        self.client.post("/pays/", {"pays": "CA", "next": "/abonnements/"})
        r = self.client.get("/abonnements/")
        self.assertContains(r, "Devenir client partenaire")
        self.assertNotContains(r, "?type=partenaire")
        self.assertContains(r, "pays de livraison en Afrique")

    def test_le_lien_du_bloc_preselectionne_le_type_partenaire(self):
        ReglagesAbonnements.objects.update_or_create(pk=1, defaults={"programme_partenaire_actif": True})
        self.client.force_login(self.awa)
        r = self.client.get("/abonnements/souscrire/confort/?type=partenaire")
        self.assertEqual(r.context["form"].initial["type_abonne"], "partenaire")
        r = self.client.get("/abonnements/souscrire/confort/")
        self.assertEqual(r.context["form"].initial["type_abonne"], "simple")

    def test_souscrire_demande_une_connexion_puis_cree_l_abonnement(self):
        self.assertEqual(self.client.get("/abonnements/souscrire/confort/").status_code, 302)
        self.client.force_login(self.awa)
        donnees = {"pays_service": self.bf.pk, "type_abonne": "simple", "rythme": "annuel", "accepte": "on"}
        sans_accord = self.client.post("/abonnements/souscrire/confort/", {k: v for k, v in donnees.items() if k != "accepte"})
        self.assertContains(sans_accord, "obligatoire")
        r = self.client.post("/abonnements/souscrire/confort/", donnees)
        abonnement = Abonnement.objects.get()
        self.assertRedirects(r, f"/abonnements/{abonnement.numero}/")
        page = self.client.get(f"/abonnements/{abonnement.numero}/")
        self.assertContains(page, "En attente du premier paiement")
        self.assertContains(page, "Gâteau de 6 parts offert")

    def test_un_client_ne_voit_pas_l_abonnement_d_un_autre(self):
        abonnement = self._souscrire()
        autre = User.objects.create_user("x@e.com", "x@e.com", "mdp-secret-1")
        self.client.force_login(autre)
        self.assertEqual(self.client.get(f"/abonnements/{abonnement.numero}/").status_code, 404)
        self.assertNotContains(self.client.get("/abonnements/mes-abonnements/"), abonnement.numero)

    def test_admin_marque_payee_et_active(self):
        abonnement = self._souscrire()
        User.objects.create_superuser("chef", "chef@example.com", "motdepasse")
        self.client.login(username="chef", password="motdepasse")
        self.assertEqual(self.client.get("/admin/abonnements/abonnement/").status_code, 200)
        self.assertEqual(self.client.get(f"/admin/abonnements/abonnement/{abonnement.pk}/change/").status_code, 200)
        echeance = abonnement.echeances.get()
        self.client.post("/admin/abonnements/echeance/", {
            "action": "action_marquer_payee", "_selected_action": [echeance.pk],
        })
        abonnement.refresh_from_db()
        self.assertEqual(abonnement.statut, "actif")

    def test_ajouter_mois_fin_de_mois(self):
        self.assertEqual(ajouter_mois(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(ajouter_mois(date(2026, 11, 15), 3), date(2027, 2, 15))