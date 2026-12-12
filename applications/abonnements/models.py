# Formules Essentielle, Confort, Premium, souscription, mensualités, programme partenaire et CIPS. Modèles prévus : Plan, Subscription, Installment, PartnerAccount, CipsEntry, LaunchQuota
from django.conf import settings
from django.db import models


class ReglagesAbonnements(models.Model):
    """Réglages des abonnements. Il n'existe qu'une seule fiche."""

    programme_partenaire_actif = models.BooleanField(
        "Programme partenaire ouvert", default=False,
        help_text="À ne cocher qu'une fois les statuts de l'entreprise validés par un juriste.",
    )
    jours_de_grace = models.PositiveSmallIntegerField(
        "Jours de retard tolérés", default=0,
        help_text="Nombre de jours après l'échéance avant que l'abonnement soit suspendu.",
    )

    class Meta:
        verbose_name = "réglages des abonnements"
        verbose_name_plural = "réglages des abonnements"

    def save(self, *args, **kwargs):
        self.pk = 1  # une seule fiche
        super().save(*args, **kwargs)

    @classmethod
    def charger(cls):
        fiche, _ = cls.objects.get_or_create(pk=1)
        return fiche

    def __str__(self):
        return "Réglages des abonnements"


class FormuleAbonnement(models.Model):
    """Essentielle, Confort ou Premium. Les prix sont dans l'application tarifs (un prix par zone)."""

    code = models.SlugField(max_length=30, unique=True, help_text="essentielle, confort, premium : ne pas changer.")
    nom = models.CharField(max_length=60)
    ordre = models.PositiveSmallIntegerField(default=0)
    active = models.BooleanField(default=True, help_text="Décoché : plus de nouvelle souscription.")
    quota_partenaires = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="Places de lancement du programme partenaire. Vide = illimité."
    )

    class Meta:
        verbose_name = "formule d'abonnement"
        verbose_name_plural = "formules d'abonnement"
        ordering = ["ordre", "nom"]

    def __str__(self):
        return self.nom


class Avantage(models.Model):
    formule = models.ForeignKey(FormuleAbonnement, on_delete=models.CASCADE, related_name="avantages")
    libelle = models.CharField(max_length=160)
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordre", "id"]

    def __str__(self):
        return self.libelle


class Abonnement(models.Model):
    class Type(models.TextChoices):
        SIMPLE = "simple", "Abonné simple"
        PARTENAIRE = "partenaire", "Client partenaire"

    class Rythme(models.TextChoices):
        ANNUEL = "annuel", "Annuel"
        MENSUEL = "mensuel", "Mensuel, sur 12 mois"

    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente du premier paiement"
        ACTIF = "actif", "Actif"
        SUSPENDU = "suspendu", "Suspendu (paiement en retard)"
        TERMINE = "termine", "Terminé"
        ANNULE = "annule", "Annulé"

    # Un client a au plus un abonnement dans l'un de ces états
    STATUTS_EN_COURS = ["en_attente", "actif", "suspendu"]

    numero = models.CharField(max_length=20, unique=True, blank=True, editable=False)
    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="abonnements")
    formule = models.ForeignKey(FormuleAbonnement, on_delete=models.PROTECT, related_name="abonnements")
    type = models.CharField(max_length=20, choices=Type.choices, default=Type.SIMPLE)
    rythme = models.CharField(max_length=20, choices=Rythme.choices)

    # Le prix suit le pays où les surprises sont livrées
    pays_service = models.ForeignKey("noyau.Pays", on_delete=models.PROTECT, related_name="+")
    zone_tarifaire = models.ForeignKey("noyau.ZoneTarifaire", on_delete=models.PROTECT, related_name="+")
    devise = models.CharField(max_length=3)
    montant_echeance = models.DecimalField(max_digits=12, decimal_places=2)
    nom_beneficiaire = models.CharField(max_length=120, blank=True)

    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.EN_ATTENTE)
    date_debut = models.DateField(null=True, blank=True)
    date_fin = models.DateField(null=True, blank=True)
    conditions_acceptees_le = models.DateTimeField()
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "abonnement"
        verbose_name_plural = "abonnements"
        ordering = ["-cree_le"]

    def __str__(self):
        return self.numero or f"Abonnement {self.pk}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.numero:
            self.numero = f"AB-{self.pk:05d}"
            super().save(update_fields=["numero"])


class Echeance(models.Model):
    class Statut(models.TextChoices):
        A_PAYER = "a_payer", "À payer"
        PAYEE = "payee", "Payée"
        EN_RETARD = "en_retard", "En retard"

    abonnement = models.ForeignKey(Abonnement, on_delete=models.CASCADE, related_name="echeances")
    rang = models.PositiveSmallIntegerField()
    date_echeance = models.DateField()
    montant = models.DecimalField(max_digits=12, decimal_places=2)
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.A_PAYER)
    date_paiement = models.DateTimeField(null=True, blank=True)
    mode_paiement = models.CharField(max_length=40, blank=True)
    reference = models.CharField(max_length=120, blank=True)
    rappel_envoye_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "échéance"
        verbose_name_plural = "échéances"
        ordering = ["abonnement", "rang"]
        constraints = [
            models.UniqueConstraint(fields=["abonnement", "rang"], name="echeance_unique_par_rang")
        ]

    def __str__(self):
        return f"{self.abonnement} : échéance {self.rang}"