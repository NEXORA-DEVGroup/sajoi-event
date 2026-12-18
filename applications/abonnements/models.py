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

    # Moteur CIPS (actif seulement si le programme partenaire est ouvert). Valeurs de départ à confirmer avec le client.
    class BaseSeuils(models.TextChoices):
        POINTS = "points", "Points CIPS accumulés"
        ACHATS = "achats", "Achats cumulés du client"

    cips_taux_cotisation = models.DecimalField(
        "Part de la cotisation versée au CIPS (%)", max_digits=5, decimal_places=2, default=10,
        help_text="À confirmer avec le client.",
    )
    cips_taux_achats = models.DecimalField(
        "Part des achats versée au CIPS (%)", max_digits=5, decimal_places=2, default=5,
        help_text="À confirmer avec le client.",
    )
    cips_achats_hors_livraison = models.BooleanField(
        "Achats comptés sans les frais de livraison", default=True,
    )
    cips_base_seuils = models.CharField(
        "Les seuils se comparent à", max_length=10, choices=BaseSeuils.choices, default=BaseSeuils.POINTS,
        help_text="À confirmer avec le client : sur quoi portent les seuils de parts.",
    )
    cips_remise_a_zero = models.BooleanField(
        "Un paiement manqué remet la progression à zéro", default=True,
    )
    cips_jours_avant_remise = models.PositiveSmallIntegerField(
        "Jours de retard avant la remise à zéro", default=0,
        help_text="Compté à partir de la date d'échéance non payée.",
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
    personne_supplementaire_possible = models.BooleanField(
        "personne supplémentaire possible", default=False,
        help_text="Coché : à la souscription, l'abonné peut inclure une personne de plus dans sa formule.",
    )
    tirage_au_sort_evenement = models.BooleanField(
        "tirage au sort d'un événement par an", default=False,
        help_text="Coché : les abonnés actifs de cette formule participent au tirage au sort annuel (un événement couvert).",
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
    quantite_par_an = models.PositiveSmallIntegerField(
        "Nombre d'utilisations par an", null=True, blank=True,
        help_text="Vide : simple mention, non suivie. Renseigné : le site compte les utilisations de chaque abonné.",
    )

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
    personne_supplementaire = models.CharField("personne supplémentaire", max_length=120, blank=True)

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


class DroitAvantage(models.Model):
    """Ce qu'un abonné peut encore utiliser d'un avantage, pour son abonnement en cours."""

    abonnement = models.ForeignKey(Abonnement, on_delete=models.CASCADE, related_name="droits")
    avantage = models.ForeignKey(Avantage, on_delete=models.PROTECT, related_name="+")
    quantite_totale = models.PositiveSmallIntegerField()
    quantite_utilisee = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "droit à un avantage"
        verbose_name_plural = "droits aux avantages"
        ordering = ["avantage__ordre", "id"]
        constraints = [
            models.UniqueConstraint(fields=["abonnement", "avantage"], name="droit_unique_par_avantage")
        ]

    @property
    def restant(self):
        return self.quantite_totale - self.quantite_utilisee

    def __str__(self):
        return f"{self.abonnement} : {self.avantage} ({self.quantite_utilisee}/{self.quantite_totale})"


class UtilisationAvantage(models.Model):
    droit = models.ForeignKey(DroitAvantage, on_delete=models.CASCADE, related_name="utilisations")
    date = models.DateTimeField(auto_now_add=True)
    par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = "utilisation d'un avantage"
        verbose_name_plural = "utilisations des avantages"
        ordering = ["-date"]

    def __str__(self):
        return f"{self.droit} le {self.date:%d/%m/%Y}"


class PalierCips(models.Model):
    """Un seuil du CIPS et le nombre de parts qu'il donne. Seuil en FCFA (programme partenaire : Afrique)."""

    seuil = models.DecimalField(max_digits=12, decimal_places=2)
    parts = models.PositiveSmallIntegerField()

    class Meta:
        verbose_name = "palier CIPS"
        verbose_name_plural = "paliers CIPS"
        ordering = ["seuil"]

    def __str__(self):
        return f"{self.seuil:.0f} : {self.parts} part(s)"


class EcritureCips(models.Model):
    """Une ligne du compte CIPS d'un client partenaire. Les lignes ne sont jamais modifiées ni effacées."""

    class Type(models.TextChoices):
        COTISATION = "cotisation", "Cotisation payée"
        ACHAT = "achat", "Achat livré"
        REMISE_A_ZERO = "remise_a_zero", "Remise à zéro (paiement manqué)"

    abonnement = models.ForeignKey(Abonnement, on_delete=models.PROTECT, related_name="ecritures_cips")
    type = models.CharField(max_length=20, choices=Type.choices)
    base = models.DecimalField("Montant de départ", max_digits=12, decimal_places=2, default=0)
    montant = models.DecimalField("Points CIPS", max_digits=12, decimal_places=2)
    reference = models.CharField(max_length=60)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "écriture CIPS"
        verbose_name_plural = "écritures CIPS"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["abonnement", "reference"], name="ecriture_cips_unique")
        ]

    def __str__(self):
        return f"{self.abonnement} : {self.get_type_display()} {self.montant:.0f}"


class TirageAuSort(models.Model):
    """Le tirage au sort annuel : un abonné actif voit un de ses événements couvert par SAJOI."""

    annee = models.PositiveSmallIntegerField("année", unique=True)
    abonnement = models.ForeignKey(Abonnement, on_delete=models.PROTECT, related_name="tirages_gagnes")
    tire_le = models.DateTimeField(auto_now_add=True)
    par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    participants = models.PositiveIntegerField(default=0, help_text="Nombre d'abonnés qui participaient au tirage.")
    note = models.CharField(max_length=200, blank=True, help_text="Par exemple : l'événement choisi par le gagnant.")

    class Meta:
        verbose_name = "tirage au sort"
        verbose_name_plural = "tirages au sort"
        ordering = ["-annee"]

    def __str__(self):
        return f"Tirage {self.annee} : {self.abonnement.numero}"

