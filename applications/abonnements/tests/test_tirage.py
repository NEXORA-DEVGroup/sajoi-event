from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from applications.abonnements.models import Abonnement, FormuleAbonnement, TirageAuSort
from applications.abonnements.services import marquer_payee, souscrire
from applications.abonnements.tirage import effectuer_tirage, participants
from applications.noyau.models import ParametresSite, Pays, ZoneTarifaire

User = get_user_model()


class PersonneSupplementaireEtTirageTests(TestCase):
    def setUp(self):
        afrique = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        self.bf = Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=afrique)
        call_command("charger_abonnements", verbosity=0)
        self.ess = FormuleAbonnement.objects.get(code="essentielle")
        self.conf = FormuleAbonnement.objects.get(code="confort")

    def _abo(self, email, formule, payer=True, **kw):
        u = User.objects.create_user(email, email, "mdp-secret-1", first_name="Cl")
        a = souscrire(client=u, formule=formule, type_abonne="simple", rythme="annuel", pays_service=self.bf, **kw)
        if payer:
            marquer_payee(a.echeances.first(), mode="test")
        return a

    def test_essentielle_accepte_une_personne_supplementaire(self):
        self.assertTrue(self.ess.personne_supplementaire_possible)
        a = self._abo("a@e.com", self.ess, personne_supplementaire="Fatou")
        self.assertEqual(a.personne_supplementaire, "Fatou")

    def test_formule_sans_option_ignore_la_personne(self):
        a = self._abo("b@e.com", self.conf, personne_supplementaire="Fatou")
        self.assertEqual(a.personne_supplementaire, "")

    def test_le_formulaire_montre_le_champ_selon_la_formule(self):
        u = User.objects.create_user("c@e.com", "c@e.com", "mdp-secret-1")
        self.client.force_login(u)
        self.assertContains(self.client.get(reverse("abonnements:souscrire", args=["essentielle"])), "Personne supplémentaire")
        self.assertNotContains(self.client.get(reverse("abonnements:souscrire", args=["confort"])), "Personne supplémentaire")

    def test_seuls_les_abonnes_actifs_des_formules_concernees_participent(self):
        actif = self._abo("d@e.com", self.ess)
        self._abo("e@e.com", self.ess, payer=False)
        self._abo("f@e.com", self.conf)
        self.assertEqual(list(participants()), [actif])

    def test_tirage_une_fois_par_an_et_gagnant_prevenu(self):
        actif = self._abo("g@e.com", self.ess)
        mail.outbox.clear()
        t = effectuer_tirage(2026)
        self.assertEqual(t.abonnement, actif)
        self.assertEqual(t.participants, 1)
        with self.assertRaises(ValueError):
            effectuer_tirage(2026)

    def test_tirage_sans_participant(self):
        with self.assertRaises(ValueError):
            effectuer_tirage(2026)

    def test_gestion_lancer_le_tirage(self):
        self._abo("h@e.com", self.ess)
        boss = User.objects.create_user("boss@e.com", "boss@e.com", "mdp-secret-1", role="proprietaire")
        self.client.force_login(boss)
        self.assertContains(self.client.get(reverse("gestion:tirage")), "Lancer le tirage")
        self.client.post(reverse("gestion:lancer_tirage"))
        self.assertEqual(TirageAuSort.objects.count(), 1)
        self.assertContains(self.client.get(reverse("gestion:tirage")), "a déjà été effectué")

    def test_le_client_voit_sa_victoire(self):
        a = self._abo("i@e.com", self.ess)
        effectuer_tirage(__import__("django.utils.timezone", fromlist=["x"]).localdate().year)
        self.client.force_login(a.client)
        self.assertContains(self.client.get(reverse("abonnements:detail", args=[a.numero])), "tiré au sort")

    def test_un_client_ne_peut_pas_lancer_le_tirage(self):
        u = User.objects.create_user("j@e.com", "j@e.com", "mdp-secret-1")
        self.client.force_login(u)
        self.assertEqual(self.client.post(reverse("gestion:lancer_tirage")).status_code, 403)


class InfosLegalesTests(TestCase):
    def test_remplit_sans_ecraser(self):
        s = ParametresSite.charger()
        s.numero_fiscal = "DEJA"
        s.save()
        call_command("charger_infos_legales", verbosity=0)
        s.refresh_from_db()
        self.assertEqual(s.numero_fiscal, "DEJA")
        self.assertEqual(s.numero_registre, "BF-OUA-01-2025-B13-14858")
