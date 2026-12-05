# Catégories Pâtisserie, Décoration, Surprise et produits de la boutique. Modèles prévus : Category, Product, ProductImage, Stock
from django.db import models

from applications.tarifs.models import ArticleTarifaire


class Categorie(models.Model):
    """Pâtisserie, Décoration ou Surprise."""

    nom = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=80, unique=True)
    description = models.TextField(blank=True)
    sur_mesure = models.BooleanField(
        default=False,
        help_text="Cochée : le client personnalise sa commande (gâteaux, décoration). "
        "Décochée : boutique classique (Surprise).",
    )
    ordre = models.PositiveSmallIntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "catégorie"
        verbose_name_plural = "catégories"
        ordering = ["ordre", "nom"]

    def __str__(self):
        return self.nom


class Produit(models.Model):
    categorie = models.ForeignKey(Categorie, on_delete=models.PROTECT, related_name="produits")
    nom = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    description = models.TextField(blank=True)
    actif = models.BooleanField(default=True, help_text="Décoché : le produit n'apparaît plus sur le site.")
    personnalisable = models.BooleanField(
        default=False,
        help_text="Cochée : le client peut indiquer un nom et téléverser un modèle (muffins, biscuits).",
    )
    suivre_stock = models.BooleanField(default=False)
    quantite_en_stock = models.PositiveIntegerField(default=0)

    # Le prix de chaque produit passe par l'application tarifs (un prix par zone, avec historique).
    article_tarifaire = models.OneToOneField(
        ArticleTarifaire, null=True, blank=True, editable=False,
        on_delete=models.SET_NULL, related_name="produit",
    )
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "produit"
        verbose_name_plural = "produits"
        ordering = ["categorie__ordre", "nom"]

    def __str__(self):
        return self.nom

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.article_tarifaire_id is None:
            self.article_tarifaire = ArticleTarifaire.objects.create(
                code=f"produit-{self.pk}", nom=self.nom, categorie=ArticleTarifaire.Categorie.AUTRE
            )
            super().save(update_fields=["article_tarifaire"])
        elif self.article_tarifaire.nom != self.nom:
            ArticleTarifaire.objects.filter(pk=self.article_tarifaire_id).update(nom=self.nom)

    @property
    def disponible(self):
        return self.actif and (not self.suivre_stock or self.quantite_en_stock > 0)


class ImageProduit(models.Model):
    produit = models.ForeignKey(Produit, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="produits/")
    legende = models.CharField(max_length=120, blank=True)
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "image de produit"
        verbose_name_plural = "images de produit"
        ordering = ["ordre", "id"]

    def __str__(self):
        return self.legende or f"Image de {self.produit}"