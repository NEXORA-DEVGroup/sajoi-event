from datetime import date
from decimal import Decimal

from django.test import TestCase

from applications.noyau.models import ZoneTarifaire
from applications.personnalisation.calculs import calculer_prix_gateau
from applications.personnalisation.models import OptionGateau
from applications.tarifs.models import ArticleTarifaire, Tarif
from applications.tarifs.selecteurs import TarifManquant


class CalculPrixGateauTests(TestCase):
    def setUp(self):
        self.zone = ZoneTarifaire.objects.create(code="afrique", nom="Afrique", devise="XOF")
        part = ArticleTarifaire.objects.create(code="gateau_part", nom="Part")
        etage = ArticleTarifaire.objects.create(code="gateau_etage_supp", nom="Étage")
        Tarif.objects.create(article=part, zone=self.zone, montant=Decimal("1500"), date_effet=date(2026, 1, 1))
        Tarif.objects.create(article=etage, zone=self.zone, montant=Decimal("5000"), date_effet=date(2026, 1, 1))
        self.part = part

    def test_prix_avec_etages(self):
        resultat = calculer_prix_gateau(self.zone, nb_parts=20, nb_etages=2, date_ref=date(2026, 3, 1))
        self.assertEqual(resultat["total"], Decimal("35000"))
        self.assertEqual(resultat["devise"], "XOF")

    def test_option_avec_supplement(self):
        sup = ArticleTarifaire.objects.create(code="supp_coco", nom="Supplément coco")
        Tarif.objects.create(article=sup, zone=self.zone, montant=Decimal("500"), date_effet=date(2026, 1, 1))
        coco = OptionGateau.objects.create(type="gout", nom="Noix de coco", supplement=sup)
        resultat = calculer_prix_gateau(self.zone, 10, 1, options=[coco], date_ref=date(2026, 3, 1))
        self.assertEqual(resultat["total"], Decimal("15500"))

    def test_nouveau_tarif_ne_change_pas_le_passe(self):
        Tarif.objects.create(article=self.part, zone=self.zone, montant=Decimal("1800"), date_effet=date(2026, 6, 1))
        avant = calculer_prix_gateau(self.zone, 10, 1, date_ref=date(2026, 3, 1))
        apres = calculer_prix_gateau(self.zone, 10, 1, date_ref=date(2026, 7, 1))
        self.assertEqual(avant["total"], Decimal("15000"))
        self.assertEqual(apres["total"], Decimal("18000"))

    def test_tarif_manquant(self):
        autre = ZoneTarifaire.objects.create(code="international", nom="Autres", devise="CAD")
        with self.assertRaises(TarifManquant):
            calculer_prix_gateau(autre, 10, 1)