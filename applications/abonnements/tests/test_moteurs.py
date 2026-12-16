from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from applications.abonnements import cips
from applications.abonnements.models import (
    Abonnement, Avantage, DroitAvantage, EcritureCips, FormuleAbonnement, PalierCips, ReglagesAbonnements,
)
from applications.abonnements.services import marquer_payee, marquer_retards, souscrire, utiliser_droit
from applications.commandes.models import Commande
from applications.noyau.models import ParametresSite, Pays, Ville, ZoneTarifaire

User = get_user_model()


class MoteursBase(TestCase):
    def setUp(self):
        afrique = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        intl = ZoneTarifaire.objects.create(code="international", nom="Autres", devise="CAD")
        self.bf = Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=afrique)
        Pays.objects.create(nom="Canada", code_iso="CA", continent="amerique_nord", zone_tarifaire=intl)
        self.ouaga = Ville.objects.create(pays=self.bf, nom="Ouagadougou", active=True)
        ParametresSite.charger()
        call_command("charger_abonnements", verbosity=0)
        self.confort = FormuleAbonnement.objects.get(code="confort")
        self.awa = User.objects.create_user("awa@example.com", "awa@example.com", "mdp-secret-1")

    def _partenaire(self):
        ReglagesAbonnements.objects.update_or_create(pk=1, defaults={"programme_partenaire_actif": True})
        ab = souscrire(client=self.awa, formule=self.confort, type_abonne="partenaire", rythme="mensuel", pays_service=self.bf)
        return ab

    def _commande_livree(self, total, frais=0):
        c = Commande.objects.create(
            client=self.awa, nom_client="Awa", pays_livraison=self.bf, ville_livraison=self.ouaga,
            adresse_livraison="Somgandé", zone_tarifaire=self.bf.zone_tarifaire, devise="XOF",
            mode_paiement="livraison", total=total, frais_livraison=frais,
        )
        for etape in ("en_preparation", "en_livraison", "livree"):
            c.changer_statut(etape)
        return c


class AvantagesTests(MoteursBase):
    def test_les_avantages_de_depart_ne_sont_pas_chiffres(self):
        self.assertFalse(Avantage.objects.filter(quantite_par_an__isnull=False).exists())

    def test_droits_crees_a_l_activation_et_comptes(self):
        av = self.confort.avantages.first()
        av.quantite_par_an = 2
        av.save()
        ab = souscrire(client=self.awa, formule=self.confort, type_abonne="simple", rythme="annuel", pays_service=self.bf)
        self.assertEqual(ab.droits.count(), 0)  # pas avant le paiement
        marquer_payee(ab.echeances.get())
        droit = ab.droits.get()
        self.assertEqual((droit.quantite_totale, droit.restant), (2, 2))
        utiliser_droit(droit, note="gâteau retiré")
        utiliser_droit(droit)
        droit.refresh_from_db()
        self.assertEqual(droit.restant, 0)
        self.assertEqual(droit.utilisations.count(), 2)
        with self.assertRaisesMessage(ValueError, "entièrement utilisé"):
            utiliser_droit(droit)

    def test_avantage_inutilisable_si_abonnement_suspendu(self):
        av = self.confort.avantages.first()
        av.quantite_par_an = 1
        av.save()
        ab = souscrire(client=self.awa, formule=self.confort, type_abonne="simple", rythme="mensuel", pays_service=self.bf)
        marquer_payee(ab.echeances.get(rang=1))
        marquer_retards(aujourdhui=ab.echeances.get(rang=2).date_echeance + timedelta(days=1), jours_de_grace=0)
        with self.assertRaisesMessage(ValueError, "pas actif"):
            utiliser_droit(ab.droits.get())

    def test_gestion_marque_un_avantage_utilise(self):
        av = self.confort.avantages.first()
        av.quantite_par_an = 1
        av.save()
        ab = souscrire(client=self.awa, formule=self.confort, type_abonne="simple", rythme="annuel", pays_service=self.bf)
        marquer_payee(ab.echeances.get())
        patron = User.objects.create_user("p@example.com", "p@example.com", "mdp-secret-1", role="proprietaire")
        self.client.force_login(patron)
        droit = ab.droits.get()
        r = self.client.post(reverse("gestion:utiliser_avantage", args=[ab.numero, droit.pk]), {"note": "ok"})
        self.assertRedirects(r, reverse("gestion:abonnement", args=[ab.numero]))
        droit.refresh_from_db()
        self.assertEqual(droit.quantite_utilisee, 1)
        self.assertContains(self.client.get(reverse("gestion:abonnement", args=[ab.numero])), "1 / 1")
        self.client.force_login(self.awa)  # un client n'a pas accès à la gestion
        self.assertNotEqual(self.client.post(reverse("gestion:utiliser_avantage", args=[ab.numero, droit.pk])).status_code, 200)

    def test_le_client_voit_ce_qu_il_lui_reste(self):
        av = self.confort.avantages.first()
        av.quantite_par_an = 3
        av.save()
        ab = souscrire(client=self.awa, formule=self.confort, type_abonne="simple", rythme="annuel", pays_service=self.bf)
        marquer_payee(ab.echeances.get())
        self.client.force_login(self.awa)
        self.assertContains(self.client.get(reverse("abonnements:detail", args=[ab.numero])), "il en reste 3")


class CipsTests(MoteursBase):
    def test_paliers_du_client(self):
        self.assertEqual(list(PalierCips.objects.values_list("seuil", "parts")),
                         [(Decimal("50000.00"), 1), (Decimal("100000.00"), 2), (Decimal("200000.00"), 5)])

    def test_rien_ne_s_enregistre_tant_que_le_programme_est_ferme(self):
        ab = souscrire(client=self.awa, formule=self.confort, type_abonne="simple", rythme="mensuel", pays_service=self.bf)
        marquer_payee(ab.echeances.get(rang=1))
        self.assertFalse(EcritureCips.objects.exists())
        ReglagesAbonnements.objects.update(programme_partenaire_actif=False)
        self.assertIsNone(cips.enregistrer_achat(self._commande_livree(10000)))

    def test_cotisation_et_achat_alimentent_le_cips(self):
        ab = self._partenaire()  # Confort partenaire : 1000 F par mois
        marquer_payee(ab.echeances.get(rang=1))
        self.assertEqual(cips.points(ab), Decimal("100"))  # 10 % de 1000
        self._commande_livree(total=Decimal("12000"), frais=Decimal("2000"))
        self.assertEqual(cips.points(ab), Decimal("600"))  # + 5 % de 10000 (sans la livraison)
        ligne = ab.ecritures_cips.get(type="achat")
        self.assertEqual((ligne.base, ligne.montant), (Decimal("10000"), Decimal("500")))

    def test_une_meme_operation_ne_compte_qu_une_fois(self):
        ab = self._partenaire()
        premiere = ab.echeances.get(rang=1)
        marquer_payee(premiere)
        cips.enregistrer_cotisation(premiere)
        self.assertEqual(ab.ecritures_cips.count(), 1)

    def test_reglages_modifiables(self):
        ReglagesAbonnements.objects.update_or_create(pk=1, defaults={
            "programme_partenaire_actif": True, "cips_taux_cotisation": 20, "cips_taux_achats": 10,
            "cips_achats_hors_livraison": False,
        })
        ab = souscrire(client=self.awa, formule=self.confort, type_abonne="partenaire", rythme="mensuel", pays_service=self.bf)
        marquer_payee(ab.echeances.get(rang=1))
        self._commande_livree(total=Decimal("12000"), frais=Decimal("2000"))
        self.assertEqual(cips.points(ab), Decimal("200") + Decimal("1200"))

    def test_parts_selon_les_seuils_sur_les_points(self):
        ab = self._partenaire()
        for ref, montant in (("a", 49999), ("b", 1)):
            EcritureCips.objects.create(abonnement=ab, type="achat", base=0, montant=montant, reference=ref)
        self.assertEqual(cips.parts_acquises(ab), 1)  # 50 000 atteint
        self.assertEqual(cips.prochain_palier(ab).parts, 2)
        EcritureCips.objects.create(abonnement=ab, type="achat", base=0, montant=150000, reference="c")
        self.assertEqual(cips.parts_acquises(ab), 5)

    def test_seuils_sur_les_achats_si_le_reglage_le_demande(self):
        ab = self._partenaire()
        ReglagesAbonnements.objects.update(cips_base_seuils="achats")
        EcritureCips.objects.create(abonnement=ab, type="achat", base=100000, montant=5000, reference="a")
        self.assertEqual(cips.parts_acquises(ab), 2)

    def test_un_paiement_manque_remet_a_zero(self):
        ab = self._partenaire()
        marquer_payee(ab.echeances.get(rang=1))
        self._commande_livree(total=Decimal("20000"))
        self.assertEqual(cips.points(ab), Decimal("1100"))
        deuxieme = ab.echeances.get(rang=2)
        self.assertEqual(cips.appliquer_remises_a_zero(aujourdhui=deuxieme.date_echeance), 0)  # pas encore dépassée
        marquer_retards(aujourdhui=deuxieme.date_echeance + timedelta(days=1), jours_de_grace=0)
        self.assertEqual(cips.points(ab), Decimal("0"))
        self.assertEqual(ab.ecritures_cips.filter(type="remise_a_zero").count(), 1)
        marquer_retards(aujourdhui=deuxieme.date_echeance + timedelta(days=2), jours_de_grace=0)
        self.assertEqual(ab.ecritures_cips.filter(type="remise_a_zero").count(), 1)  # pas de doublon
        self.assertEqual(ab.ecritures_cips.count(), 3)  # cotisation, achat, remise : l'historique est conservé

    def test_delai_avant_remise_a_zero(self):
        ab = self._partenaire()
        ReglagesAbonnements.objects.update(cips_jours_avant_remise=10)
        marquer_payee(ab.echeances.get(rang=1))
        deuxieme = ab.echeances.get(rang=2)
        self.assertEqual(cips.appliquer_remises_a_zero(aujourdhui=deuxieme.date_echeance + timedelta(days=5)), 0)
        self.assertEqual(cips.appliquer_remises_a_zero(aujourdhui=deuxieme.date_echeance + timedelta(days=11)), 1)

    def test_remise_a_zero_desactivable(self):
        ab = self._partenaire()
        ReglagesAbonnements.objects.update(cips_remise_a_zero=False)
        marquer_payee(ab.echeances.get(rang=1))
        deuxieme = ab.echeances.get(rang=2)
        self.assertEqual(cips.appliquer_remises_a_zero(aujourdhui=deuxieme.date_echeance + timedelta(days=30)), 0)
        self.assertEqual(cips.points(ab), Decimal("100"))

    def test_affichage_gestion_et_client(self):
        ab = self._partenaire()
        marquer_payee(ab.echeances.get(rang=1))
        patron = User.objects.create_user("p@example.com", "p@example.com", "mdp-secret-1", role="proprietaire")
        self.client.force_login(patron)
        self.assertContains(self.client.get(reverse("gestion:abonnement", args=[ab.numero])), "Compte CIPS")
        self.client.force_login(self.awa)
        self.assertContains(self.client.get(reverse("abonnements:detail", args=[ab.numero])), "Votre CIPS")
        ReglagesAbonnements.objects.update(programme_partenaire_actif=False)
        self.assertNotContains(self.client.get(reverse("abonnements:detail", args=[ab.numero])), "Votre CIPS")
