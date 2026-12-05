# Grilles tarifaires par pays et devise, historique des prix. Modèles prévus : Currency, PriceGrid, PriceItem, PriceHistory
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class ArticleTarifaire(models.Model):
    """Tout ce qui a un prix : une part de gâteau, un étage, un supplément, une livraison..."""

    class Categorie(models.TextChoices):
        GATEAU = "gateau", "Gâteau"
        DECORATION = "decoration", "Décoration"
        LIVRAISON = "livraison", "Livraison"
        SERVICE = "service", "Service"
        ABONNEMENT = "abonnement", "Abonnement"
        AUTRE = "autre", "Autre"

    code = models.SlugField(max_length=60, unique=True, help_text="Identifiant interne, ne pas changer.")
    nom = models.CharField(max_length=120)
    categorie = models.CharField(max_length=20, choices=Categorie.choices, default=Categorie.AUTRE)

    class Meta:
        verbose_name = "article tarifaire"
        verbose_name_plural = "articles tarifaires"
        ordering = ["categorie", "nom"]

    def __str__(self):
        return self.nom


class Tarif(models.Model):
    """Un prix pour un article dans une zone, à partir d'une date.
    Changer un prix = ajouter une ligne avec une nouvelle date d'effet : l'historique est conservé."""

    article = models.ForeignKey(ArticleTarifaire, on_delete=models.CASCADE, related_name="tarifs")
    zone = models.ForeignKey("noyau.ZoneTarifaire", on_delete=models.PROTECT, related_name="tarifs")
    montant = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    date_effet = models.DateField(default=timezone.localdate)

    class Meta:
        ordering = ["article", "zone", "-date_effet"]
        constraints = [
            models.UniqueConstraint(
                fields=["article", "zone", "date_effet"], name="tarif_unique_par_date"
            )
        ]

    def __str__(self):
        return f"{self.article} / {self.zone.nom} : {self.montant} {self.zone.devise} (dès le {self.date_effet})"