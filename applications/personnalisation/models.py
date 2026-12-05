# Gâteaux sur mesure (parts, étages, parfums, couleurs, nom, modèle) et demandes de décoration. Modèles prévus : CakeOption, CakeOrderDetail, DecorationRequest, DecorationPhoto
from django.db import models


class OptionGateau(models.Model):
    """Un choix proposé au client pour un gâteau : un goût, une garniture ou une couleur."""

    class Type(models.TextChoices):
        GOUT = "gout", "Goût"
        GARNITURE = "garniture", "Garniture"
        COULEUR = "couleur", "Couleur"

    type = models.CharField(max_length=20, choices=Type.choices)
    nom = models.CharField(max_length=80)
    actif = models.BooleanField(default=True, help_text="Décoché : le choix disparaît du site.")
    ordre = models.PositiveSmallIntegerField(default=0, help_text="Plus petit = affiché en premier.")
    supplement = models.ForeignKey(
        "tarifs.ArticleTarifaire",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        help_text="Article de prix du supplément. Laisser vide si ce choix est gratuit.",
    )

    class Meta:
        verbose_name = "option de gâteau"
        verbose_name_plural = "options de gâteau"
        ordering = ["type", "ordre", "nom"]
        constraints = [
            models.UniqueConstraint(fields=["type", "nom"], name="option_unique_par_type")
        ]

    def __str__(self):
        return f"{self.get_type_display()} : {self.nom}"