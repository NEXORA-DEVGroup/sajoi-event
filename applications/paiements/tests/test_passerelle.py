import json
from datetime import date
from decimal import Decimal

from django.core import mail
from django.test import TestCase, override_settings

from applications.catalogue.models import Categorie, Produit
from applications.commandes.models import Commande
from applications.noyau.models import ParametresSite, Pays, Ville, ZoneTarifaire
from applications.paiements.fournisseurs.test import signer
from applications.paiements.models import MoyenPaiement, Paiement
from applications.paiements.services import moyens_disponibles
from applications.tarifs.models import Tarif

EN_LIGNE = {"afrique": "test", "international": ""}


class ParcoursPaiementEnLigneTests(TestCase):
    def setUp(self):
        self.afrique = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        self.intl = ZoneTarifaire.objects.create(code="international", nom="International", devise="CAD")
        self.bf = Pays.objects.create(nom="Burkina Faso", code_iso="BF", continent="afrique", zone_tarifaire=self.afrique)
        self.ca = Pays.objects.create(nom="Canada", code_iso="CA", continent="amerique", zone_tarifaire=self.intl)
        self.ouaga = Ville.objects.create(pays=self.bf, nom="Ouagadougou", active=True)
        self.montreal = Ville.objects.create(pays=self.ca, nom="Montréal", active=True)
        ParametresSite.charger()
        for code, ordre in [("livraison", 1), ("mobile_money", 2), ("carte", 3)]:
            MoyenPaiement.objects.create(code=code, actif=True, ordre=ordre)
        produit = Produit.objects.create(categorie=Categorie.objects.create(nom="S", slug="s"), nom="Vélo", slug="velo")
        d = date(2026, 1, 1)
        Tarif.objects.create(article=produit.article_tarifaire, zone=self.afrique, montant=Decimal("85000"), date_effet=d)
        Tarif.objects.create(article=produit.article_tarifaire, zone=self.intl, montant=Decimal("250"), date_effet=d)
        self.produit = produit

    def _commander(self, mode, ville=None, **extra):
        self.client.post(f"/panier/ajouter/{self.produit.pk}/", {"quantite": 1})
        donnees = {"nom_client": "Awa Traoré", "telephone": "+226 70 00 00 00", "email": "awa@example.com",
                   "ville": (ville or self.ouaga).pk, "adresse_livraison": "Somgandé", "mode_paiement": mode}
        donnees.update(extra)
        return self.client.post("/commande/", donnees)

    def test_sans_prestataire_seul_le_paiement_a_la_livraison_est_propose(self):
        with override_settings(DEBUG=True, PAIEMENTS_FOURNISSEURS={"afrique": "", "international": ""}):
            self.assertEqual([m.code for m in moyens_disponibles(self.afrique)], ["livraison"])
            self.assertNotContains(self.client.get("/commande/", follow=True), "Mobile Money")

    def test_le_prestataire_de_test_est_ignore_hors_developpement(self):
        with override_settings(DEBUG=False, PAIEMENTS_FOURNISSEURS=EN_LIGNE):
            self.assertEqual([m.code for m in moyens_disponibles(self.afrique)], ["livraison"])

    def test_chaque_zone_a_son_prestataire(self):
        with override_settings(DEBUG=True, PAIEMENTS_FOURNISSEURS=EN_LIGNE):
            self.assertEqual({m.code for m in moyens_disponibles(self.afrique)}, {"livraison", "mobile_money", "carte"})
            self.assertEqual([m.code for m in moyens_disponibles(self.intl)], ["livraison"])

    def test_paiement_reussi_confirme_la_commande_et_envoie_le_recu(self):
        with override_settings(DEBUG=True, PAIEMENTS_FOURNISSEURS=EN_LIGNE):
            r = self._commander("carte")
            paiement = Paiement.objects.get()
            self.assertRedirects(r, f"/paiements/test/{paiement.pk}/", fetch_redirect_response=False)
            self.assertEqual(paiement.statut, Paiement.Statut.EN_ATTENTE)
            r = self.client.post(f"/paiements/test/{paiement.pk}/", {"resultat": "reussi"})
            numero = Commande.objects.get().numero
            self.assertRedirects(r, f"/paiements/commande/{numero}/")
            paiement.refresh_from_db()
            self.assertEqual(paiement.statut, Paiement.Statut.REUSSI)
            page = self.client.get(f"/paiements/commande/{numero}/")
            self.assertContains(page, "Paiement reçu")
            self.assertContains(page, "Télécharger mon reçu")
        self.assertTrue(any("REC-" in (m.attachments[0][0] if m.attachments else "") for m in mail.outbox))

    def test_paiement_echoue_puis_nouvel_essai_reussi(self):
        with override_settings(DEBUG=True, PAIEMENTS_FOURNISSEURS=EN_LIGNE):
            self._commander("carte")
            premier = Paiement.objects.get()
            self.client.post(f"/paiements/test/{premier.pk}/", {"resultat": "echoue"})
            numero = Commande.objects.get().numero
            page = self.client.get(f"/paiements/commande/{numero}/")
            self.assertContains(page, "Le paiement n'a pas abouti")
            r = self.client.post(f"/paiements/commande/{numero}/reessayer/", {"mode_paiement": "mobile_money"})
            second = Paiement.objects.exclude(pk=premier.pk).get()
            self.assertRedirects(r, f"/paiements/test/{second.pk}/", fetch_redirect_response=False)
            self.assertEqual(second.mode, "mobile_money")
            self.assertEqual(Commande.objects.get().mode_paiement, "mobile_money")
            self.client.post(f"/paiements/test/{second.pk}/", {"resultat": "reussi"})
            self.assertEqual(Paiement.objects.filter(statut="reussi").count(), 1)

    def test_nouvel_essai_remplace_le_paiement_reste_en_attente(self):
        with override_settings(DEBUG=True, PAIEMENTS_FOURNISSEURS=EN_LIGNE):
            self._commander("carte")
            numero = Commande.objects.get().numero
            self.client.post(f"/paiements/commande/{numero}/reessayer/", {"mode_paiement": "carte"})
            self.assertEqual(Paiement.objects.filter(statut="en_attente").count(), 1)
            self.assertEqual(Paiement.objects.filter(statut="echoue").count(), 1)

    def test_un_inconnu_ne_voit_pas_la_page_de_paiement(self):
        with override_settings(DEBUG=True, PAIEMENTS_FOURNISSEURS=EN_LIGNE):
            self._commander("carte")
            numero = Commande.objects.get().numero
            self.client.cookies.clear()
            self.assertEqual(self.client.get(f"/paiements/commande/{numero}/").status_code, 404)
            paiement = Paiement.objects.get()
            self.assertEqual(self.client.post(f"/paiements/test/{paiement.pk}/", {"resultat": "reussi"}).status_code, 404)

    def test_la_passerelle_de_test_n_existe_pas_en_production(self):
        with override_settings(DEBUG=True, PAIEMENTS_FOURNISSEURS=EN_LIGNE):
            self._commander("carte")
            paiement = Paiement.objects.get()
        with override_settings(DEBUG=False):
            self.assertEqual(self.client.get(f"/paiements/test/{paiement.pk}/").status_code, 404)

    def test_paiement_a_la_livraison_sans_passer_par_un_prestataire(self):
        with override_settings(DEBUG=True, PAIEMENTS_FOURNISSEURS=EN_LIGNE):
            r = self._commander("livraison")
            numero = Commande.objects.get().numero
            self.assertRedirects(r, f"/commande/confirmation/{numero}/")
            self.assertContains(self.client.get(f"/paiements/commande/{numero}/"), "Paiement à la livraison")

    def test_la_confirmation_propose_de_payer_une_commande_non_payee(self):
        with override_settings(DEBUG=True, PAIEMENTS_FOURNISSEURS=EN_LIGNE):
            self._commander("carte")
            numero = Commande.objects.get().numero
            self.assertContains(self.client.get(f"/commande/confirmation/{numero}/"), "Payer ma commande")


@override_settings(DEBUG=True, PAIEMENTS_FOURNISSEURS=EN_LIGNE)
class NotificationTests(TestCase):
    """La notification (webhook) du prestataire : signée, rejouable sans effet de bord."""

    setUp = ParcoursPaiementEnLigneTests.setUp
    _commander = ParcoursPaiementEnLigneTests._commander

    def _paiement_en_attente(self):
        self._commander("carte")
        return Paiement.objects.get()

    def _notifier(self, reference, statut, signature=None):
        corps = json.dumps({"reference": reference, "statut": statut}).encode()
        return self.client.post(
            "/paiements/notification/test/", data=corps, content_type="application/json",
            headers={"X-Signature": signature if signature is not None else signer(corps)},
        )

    def test_notification_signee_confirme_le_paiement(self):
        p = self._paiement_en_attente()
        self.assertEqual(self._notifier(p.reference_externe, "reussi").status_code, 200)
        p.refresh_from_db()
        self.assertEqual(p.statut, Paiement.Statut.REUSSI)

    def test_notification_rejouee_ne_renvoie_pas_deux_recus(self):
        p = self._paiement_en_attente()
        self._notifier(p.reference_externe, "reussi")
        envoyes = len(mail.outbox)
        self._notifier(p.reference_externe, "reussi")
        self.assertEqual(len(mail.outbox), envoyes)

    def test_notification_d_echec(self):
        p = self._paiement_en_attente()
        self._notifier(p.reference_externe, "echoue")
        p.refresh_from_db()
        self.assertEqual(p.statut, Paiement.Statut.ECHOUE)

    def test_mauvaise_signature_refusee(self):
        p = self._paiement_en_attente()
        self.assertEqual(self._notifier(p.reference_externe, "reussi", signature="faux").status_code, 400)
        p.refresh_from_db()
        self.assertEqual(p.statut, Paiement.Statut.EN_ATTENTE)

    def test_un_echec_tardif_ne_defait_pas_un_paiement_reussi(self):
        p = self._paiement_en_attente()
        self._notifier(p.reference_externe, "reussi")
        self._notifier(p.reference_externe, "echoue")
        p.refresh_from_db()
        self.assertEqual(p.statut, Paiement.Statut.REUSSI)

    def test_reference_inconnue_et_prestataire_inconnu(self):
        self.assertEqual(self._notifier("TEST-0", "reussi").status_code, 404)
        self.assertEqual(self.client.post("/paiements/notification/inconnu/").status_code, 404)
