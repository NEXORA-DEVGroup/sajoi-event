# Enregistrement des modèles de catalogue dans l'admin Django
from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from unfold.admin import ModelAdmin, TabularInline

from applications.noyau.models import ZoneTarifaire
from applications.tarifs.selecteurs import tarif_en_vigueur

from .models import Categorie, ImageProduit, Produit


@admin.register(Categorie)
class CategorieAdmin(ModelAdmin):
    list_display = ("nom", "sur_mesure", "ordre", "active")
    list_editable = ("ordre", "active")
    prepopulated_fields = {"slug": ("nom",)}


class ImageProduitInline(TabularInline):
    model = ImageProduit
    extra = 1


@admin.register(Produit)
class ProduitAdmin(ModelAdmin):
    list_display = ("nom", "categorie", "actif", "personnalisable", "quantite_en_stock", "prix_actuels")
    list_filter = ("categorie", "actif", "personnalisable")
    search_fields = ("nom",)
    prepopulated_fields = {"slug": ("nom",)}
    inlines = [ImageProduitInline]
    readonly_fields = ("prix_actuels", "modifier_les_prix")

    @admin.display(description="Prix actuels")
    def prix_actuels(self, obj):
        if obj is None or obj.article_tarifaire_id is None:
            return "Enregistrez d'abord le produit."
        lignes = []
        for zone in ZoneTarifaire.objects.all():
            tarif = tarif_en_vigueur(obj.article_tarifaire.code, zone)
            lignes.append(f"{zone.nom} : {tarif.montant} {zone.devise}" if tarif else f"{zone.nom} : prix à saisir")
        return " | ".join(lignes)

    @admin.display(description="Modifier les prix")
    def modifier_les_prix(self, obj):
        if obj is None or obj.article_tarifaire_id is None:
            return "-"
        url = reverse("admin:tarifs_articletarifaire_change", args=[obj.article_tarifaire_id])
        return format_html('<a href="{}">Ouvrir la fiche de prix (par zone, avec historique)</a>', url)