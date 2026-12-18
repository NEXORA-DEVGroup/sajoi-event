from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class ZoneTarifaire(models.Model):
    """Une zone de prix : Afrique (FCFA) ou International (CAD)."""

    code = models.SlugField(max_length=30, unique=True)
    nom = models.CharField(max_length=80)
    devise = models.CharField(max_length=3, help_text="Code de la devise : XOF, CAD...")
    seuil_livraison_gratuite = models.DecimalField(
        "seuil de livraison offerte",
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
        help_text="Montant d'achats (hors livraison) à partir duquel la livraison est offerte, dans la devise de la zone. Laissez vide pour ne pas offrir la livraison.",
    )

    class Meta:
        verbose_name = "zone tarifaire"
        verbose_name_plural = "zones tarifaires"

    def offre_livraison(self, sous_total):
        """Où en est le panier par rapport au seuil de livraison offerte (None si la zone n'en a pas)."""
        if not self.seuil_livraison_gratuite:
            return None
        reste = self.seuil_livraison_gratuite - sous_total
        return {"seuil": self.seuil_livraison_gratuite, "atteint": reste <= 0, "reste": max(reste, 0)}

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


class TarifLivraison(models.Model):
    """Un palier de frais de livraison d'une ville (par exemple : jusqu'à 5 km, 1 000 F).
    Le montant est dans la devise du pays de la ville."""

    ville = models.ForeignKey(Ville, on_delete=models.CASCADE, related_name="tarifs_livraison")
    libelle = models.CharField(max_length=80, help_text="Ex. : Jusqu'à 5 km")
    frais = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "palier de livraison"
        verbose_name_plural = "paliers de livraison"
        ordering = ["ville__nom", "ordre", "frais"]

    def __str__(self):
        return f"{self.ville.nom} : {self.libelle} ({self.frais:.0f})"


class SecteurLivraison(models.Model):
    """Un quartier (ou une commune) où SAJOI livre, rattaché à un palier de frais."""

    ville = models.ForeignKey(Ville, on_delete=models.CASCADE, related_name="secteurs")
    nom = models.CharField(max_length=80)
    tarif = models.ForeignKey(TarifLivraison, on_delete=models.PROTECT, related_name="secteurs")
    actif = models.BooleanField(default=True)

    class Meta:
        verbose_name = "quartier de livraison"
        verbose_name_plural = "quartiers de livraison"
        ordering = ["ville__nom", "nom"]
        constraints = [
            models.UniqueConstraint(fields=["ville", "nom"], name="secteur_unique_par_ville")
        ]

    def clean(self):
        if self.tarif_id and self.ville_id and self.tarif.ville_id != self.ville_id:
            raise ValidationError({"tarif": "Ce palier appartient à une autre ville."})

    def __str__(self):
        return f"{self.nom} ({self.ville.nom})"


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
    whatsapp = models.CharField(
        "numéro WhatsApp",
        max_length=30,
        blank=True,
        help_text="Au format international, par exemple +226 70 00 00 00. Laissez vide pour masquer le bouton WhatsApp.",
    )

    # Informations légales (affichées dans les mentions légales et les conditions de vente)
    raison_sociale = models.CharField(max_length=120, blank=True)
    forme_juridique = models.CharField(max_length=80, blank=True)
    numero_registre = models.CharField("RCCM / NEQ", max_length=60, blank=True)
    numero_fiscal = models.CharField("IFU / numéro fiscal", max_length=60, blank=True)
    responsable_publication = models.CharField(max_length=120, blank=True)
    hebergeur = models.CharField("hébergeur du site", max_length=160, blank=True)

    class Meta:
        verbose_name = "paramètres du site"
        verbose_name_plural = "paramètres du site"

    def save(self, *args, **kwargs):
        self.pk = 1  # une seule fiche
        super().save(*args, **kwargs)

    @property
    def whatsapp_chiffres(self):
        """Le numéro WhatsApp réduit aux chiffres, comme l'attend le lien wa.me."""
        return "".join(c for c in self.whatsapp if c.isdigit())

    @classmethod
    def charger(cls):
        fiche, _ = cls.objects.get_or_create(pk=1)
        return fiche

    def __str__(self):
        return self.nom_site


class DiapositiveAccueil(models.Model):
    """Une image du diaporama de la page d'accueil (gâteaux, voitures surprise, maisons décorées...)."""

    image = models.ImageField(
        upload_to="accueil/",
        help_text="Format 4 pour 3, idéalement 1200 x 900 pixels et moins de 500 Ko. Une photo en hauteur est affichée en entier sur un fond flouté.",
    )
    legende = models.CharField(
        "légende", max_length=120, blank=True,
        help_text="Courte description : affichée sur l'image et lue par les lecteurs d'écran.",
    )
    lien = models.CharField(
        max_length=200, blank=True,
        help_text="Facultatif : page ouverte au clic, par exemple /catalogue/patisserie/ ou /decoration/.",
    )
    ordre = models.PositiveSmallIntegerField(default=0, help_text="Les petits numéros passent en premier.")
    active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "diapositive de l'accueil"
        verbose_name_plural = "diapositives de l'accueil"
        ordering = ["ordre", "id"]

    def __str__(self):
        return self.legende or f"Diapositive {self.pk}"
