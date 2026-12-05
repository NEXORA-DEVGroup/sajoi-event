# Contenus du site, pays, villes actives, paramètres généraux. Modèles prévus : SiteSettings, Country, City, Banner, StaticPage
from django.db import models


class ZoneTarifaire(models.Model):
    """Une zone de prix : Afrique (FCFA) ou International (CAD)."""

    code = models.SlugField(max_length=30, unique=True)
    nom = models.CharField(max_length=80)
    devise = models.CharField(max_length=3, help_text="Code de la devise : XOF, CAD...")

    class Meta:
        verbose_name = "zone tarifaire"
        verbose_name_plural = "zones tarifaires"

    def __str__(self):
        return f"{self.nom} ({self.devise})"


class Pays(models.Model):
    class Continent(models.TextChoices):
        AFRIQUE = "afrique", "Afrique"
        EUROPE = "europe", "Europe"
        AMERIQUE_NORD = "amerique_nord", "Amérique du Nord"
        AMERIQUE_SUD = "amerique_sud", "Amérique du Sud"
        ASIE = "asie", "Asie"
        OCEANIE = "oceanie", "Océanie"

    nom = models.CharField(max_length=80, unique=True)
    code_iso = models.CharField(max_length=2, unique=True, help_text="Ex. : BF, CA")
    continent = models.CharField(max_length=20, choices=Continent.choices)
    zone_tarifaire = models.ForeignKey(
        ZoneTarifaire, on_delete=models.PROTECT, related_name="pays"
    )
    actif = models.BooleanField(
        default=True, help_text="Décoché : SAJOI ne livre pas dans ce pays."
    )

    class Meta:
        verbose_name = "pays"
        verbose_name_plural = "pays"
        ordering = ["nom"]

    def __str__(self):
        return self.nom


class Ville(models.Model):
    pays = models.ForeignKey(Pays, on_delete=models.CASCADE, related_name="villes")
    nom = models.CharField(max_length=80)
    active = models.BooleanField(
        default=False, help_text="Cochée : SAJOI est implantée et livre dans cette ville."
    )

    class Meta:
        ordering = ["pays__nom", "nom"]
        constraints = [
            models.UniqueConstraint(fields=["pays", "nom"], name="ville_unique_par_pays")
        ]

    def __str__(self):
        return f"{self.nom}, {self.pays}"


class ParametresSite(models.Model):
    """Réglages généraux du site. Il n'existe qu'une seule fiche."""

    nom_site = models.CharField(max_length=80, default="SAJOI Event")
    slogan = models.CharField(
        max_length=160, blank=True, default="Là où les souvenirs deviennent éternels"
    )
    adresse = models.CharField(max_length=200, blank=True)
    telephone_burkina = models.CharField(max_length=40, blank=True)
    telephone_canada = models.CharField(max_length=40, blank=True)
    email_contact = models.EmailField(blank=True)

    class Meta:
        verbose_name = "paramètres du site"
        verbose_name_plural = "paramètres du site"

    def save(self, *args, **kwargs):
        self.pk = 1  # une seule fiche
        super().save(*args, **kwargs)

    @classmethod
    def charger(cls):
        fiche, _ = cls.objects.get_or_create(pk=1)
        return fiche

    def __str__(self):
        return self.nom_site