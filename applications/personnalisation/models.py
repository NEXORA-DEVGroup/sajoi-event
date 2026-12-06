from django.core.validators import MinValueValidator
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


class DemandeDecoration(models.Model):
    """Une demande de décoration : le client décrit son espace, l'équipe répond par un devis."""

    class TypeEvenement(models.TextChoices):
        MARIAGE = "mariage", "Mariage"
        ANNIVERSAIRE = "anniversaire", "Anniversaire"
        BAPTEME = "bapteme", "Baptême"
        BABY_SHOWER = "baby_shower", "Baby shower"
        ENTREPRISE = "entreprise", "Soirée d'entreprise"
        AUTRE = "autre", "Autre"

    class Style(models.TextChoices):
        ELEGANT = "elegant", "Élégant"
        MODERNE = "moderne", "Moderne"
        TRADITIONNEL = "traditionnel", "Traditionnel"
        COLORE = "colore", "Fête colorée"

    class Statut(models.TextChoices):
        NOUVELLE = "nouvelle", "Nouvelle demande"
        EN_ETUDE = "en_etude", "En étude"
        DEVIS_ENVOYE = "devis_envoye", "Devis envoyé"
        ACCEPTEE = "acceptee", "Acceptée"
        REFUSEE = "refusee", "Refusée"

    numero = models.CharField(max_length=20, unique=True, blank=True, editable=False)
    client = models.ForeignKey(
        "comptes.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    nom_client = models.CharField(max_length=120)
    telephone = models.CharField(max_length=30)
    email = models.EmailField(blank=True)

    type_evenement = models.CharField(max_length=20, choices=TypeEvenement.choices)
    date_evenement = models.DateField()
    pays = models.ForeignKey("noyau.Pays", on_delete=models.PROTECT, related_name="+")
    ville = models.ForeignKey("noyau.Ville", on_delete=models.PROTECT, related_name="+")
    adresse_lieu = models.TextField()
    devise = models.CharField(max_length=3)

    longueur_m = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)])
    largeur_m = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)])
    hauteur_m = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)])
    style = models.CharField(max_length=20, choices=Style.choices, blank=True)
    couleurs = models.CharField(max_length=120, blank=True)
    budget_indicatif = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    idees = models.TextField(blank=True)

    # Suivi par l'équipe
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.NOUVELLE)
    devis_montant = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    note_interne = models.TextField(blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "demande de décoration"
        verbose_name_plural = "demandes de décoration"
        ordering = ["-cree_le"]

    def __str__(self):
        return self.numero or f"Demande {self.pk}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.numero:
            self.numero = f"DEC-{self.pk:05d}"
            super().save(update_fields=["numero"])


class PhotoDecoration(models.Model):
    demande = models.ForeignKey(DemandeDecoration, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to="decorations/")
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "photo de l'espace"
        verbose_name_plural = "photos de l'espace"
        ordering = ["id"]

    def __str__(self):
        return f"Photo {self.pk} de {self.demande}"