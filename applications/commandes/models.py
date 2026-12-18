from django.conf import settings
from django.db import models


class Commande(models.Model):
    class Statut(models.TextChoices):
        RECUE = "recue", "Commande reçue"
        EN_PREPARATION = "en_preparation", "Commande en préparation"
        EN_LIVRAISON = "en_livraison", "Commande en cours de livraison"
        LIVREE = "livree", "Commande livrée"
        ANNULEE = "annulee", "Commande annulée"

    class ModePaiement(models.TextChoices):
        CARTE = "carte", "Carte Visa"
        MOBILE_MONEY = "mobile_money", "Mobile Money"
        LIVRAISON = "livraison", "Paiement à la livraison"

    class Reception(models.TextChoices):
        CONFIRMEE = "confirmee", "Réception confirmée par le client"
        PROBLEME = "probleme", "Problème signalé par le client"
        PROBLEME_TRAITE = "probleme_traite", "Problème traité"

    # Les 4 étapes vues par le client, dans l'ordre
    ETAPES = ["recue", "en_preparation", "en_livraison", "livree"]

    numero = models.CharField(max_length=20, unique=True, blank=True, editable=False)
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="commandes",
    )
    nom_client = models.CharField(max_length=120)
    telephone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)

    pays_livraison = models.ForeignKey("noyau.Pays", on_delete=models.PROTECT, related_name="+")
    ville_livraison = models.ForeignKey("noyau.Ville", on_delete=models.PROTECT, related_name="+")
    secteur_livraison = models.ForeignKey(
        "noyau.SecteurLivraison", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    secteur_nom = models.CharField(max_length=80, blank=True)  # nom gardé tel quel, même si le quartier change
    adresse_livraison = models.TextField()

    # Zone et devise figées à la création : le prix suit le pays de LIVRAISON
    zone_tarifaire = models.ForeignKey("noyau.ZoneTarifaire", on_delete=models.PROTECT, related_name="+")
    devise = models.CharField(max_length=3)

    mode_paiement = models.CharField(max_length=20, choices=ModePaiement.choices)
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.RECUE)
    date_evenement = models.DateField(null=True, blank=True)
    frais_livraison = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    note = models.TextField(blank=True)

    # Livraison : le livreur choisi quand la commande part, puis la réponse du client une fois livrée
    livreur = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="livraisons", limit_choices_to={"role": "livreur"},
    )
    reception = models.CharField("réception", max_length=20, choices=Reception.choices, blank=True)
    reception_le = models.DateTimeField(null=True, blank=True)
    probleme_message = models.TextField("problème signalé", blank=True)

    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "commande"
        verbose_name_plural = "commandes"
        ordering = ["-cree_le"]

    def __str__(self):
        return self.numero or f"Commande {self.pk}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.numero:
            self.numero = f"SJ-{self.pk:05d}"
            super().save(update_fields=["numero"])

    def changer_statut(self, nouveau, par=None):
        """Passe à l'étape suivante (ou annule) et garde une trace dans l'historique."""
        if nouveau == self.statut:
            return
        if self.statut in (self.Statut.LIVREE, self.Statut.ANNULEE):
            raise ValueError("Cette commande est terminée, son statut ne peut plus changer.")
        if nouveau != self.Statut.ANNULEE:
            if nouveau not in self.ETAPES or self.ETAPES.index(nouveau) != self.ETAPES.index(self.statut) + 1:
                raise ValueError("On ne peut passer qu'à l'étape suivante.")
        self.statut = nouveau
        self.save(update_fields=["statut", "modifie_le"])
        HistoriqueStatut.objects.create(commande=self, statut=nouveau, par=par)
        if nouveau == self.Statut.LIVREE:
            from applications.paiements.services import enregistrer_livraison

            enregistrer_livraison(self)

            from applications.abonnements.cips import enregistrer_achat

            enregistrer_achat(self)


class LigneCommande(models.Model):
    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name="lignes")
    produit = models.ForeignKey(
        "catalogue.Produit", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    libelle = models.CharField(max_length=200)
    quantite = models.PositiveIntegerField(default=1)
    prix_unitaire = models.DecimalField(max_digits=12, decimal_places=2)
    montant = models.DecimalField(max_digits=12, decimal_places=2)
    details = models.JSONField(default=dict, blank=True)  # parts, étages, goût, nom sur le gâteau...

    def __str__(self):
        return f"{self.libelle} x {self.quantite}"


class HistoriqueStatut(models.Model):
    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name="historique")
    statut = models.CharField(max_length=20, choices=Commande.Statut.choices)
    date = models.DateTimeField(auto_now_add=True)
    par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "historique de statut"
        verbose_name_plural = "historique des statuts"
        ordering = ["date", "id"]

    def __str__(self):
        return f"{self.commande} : {self.get_statut_display()}"