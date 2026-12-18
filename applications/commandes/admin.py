from django.contrib import admin
from django.core.files.storage import default_storage
from django.utils.html import format_html
from unfold.admin import ModelAdmin, TabularInline

from .models import Commande, HistoriqueStatut, LigneCommande


class LigneCommandeInline(TabularInline):
    model = LigneCommande
    extra = 0
    can_delete = False
    readonly_fields = ("libelle", "quantite", "prix_unitaire", "montant", "details", "modele")

    @admin.display(description="Modèle joint")
    def modele(self, obj):
        chemin = (obj.details or {}).get("modele")
        if not chemin:
            return "-"
        return format_html('<a href="{}" target="_blank">Ouvrir le modèle</a>', default_storage.url(chemin))

    def has_add_permission(self, request, obj=None):
        return False


class HistoriqueStatutInline(TabularInline):
    model = HistoriqueStatut
    extra = 0
    can_delete = False
    readonly_fields = ("statut", "date", "par")

    def has_add_permission(self, request, obj=None):
        return False


def _appliquer(modeladmin, request, queryset, statut):
    reussies = 0
    for commande in queryset:
        try:
            commande.changer_statut(statut, par=request.user)
            reussies += 1
        except ValueError:
            pass
    modeladmin.message_user(request, f"{reussies} commande(s) mise(s) à jour.")


@admin.action(description="Passer en préparation")
def passer_en_preparation(modeladmin, request, queryset):
    _appliquer(modeladmin, request, queryset, "en_preparation")


@admin.action(description="Passer en cours de livraison")
def passer_en_livraison(modeladmin, request, queryset):
    _appliquer(modeladmin, request, queryset, "en_livraison")


@admin.action(description="Marquer comme livrée")
def passer_livree(modeladmin, request, queryset):
    _appliquer(modeladmin, request, queryset, "livree")


@admin.action(description="Annuler la commande")
def annuler(modeladmin, request, queryset):
    _appliquer(modeladmin, request, queryset, "annulee")


@admin.register(Commande)
class CommandeAdmin(ModelAdmin):
    list_display = ("numero", "nom_client", "statut", "total", "devise", "pays_livraison", "mode_paiement", "cree_le")
    list_filter = ("statut", "reception", "livreur", "zone_tarifaire", "mode_paiement", "pays_livraison")
    search_fields = ("numero", "nom_client", "telephone", "email")
    date_hierarchy = "cree_le"
    inlines = [LigneCommandeInline, HistoriqueStatutInline]
    actions = [passer_en_preparation, passer_en_livraison, passer_livree, annuler]
    readonly_fields = (
        "numero", "client", "zone_tarifaire", "devise", "statut", "secteur_livraison", "secteur_nom",
        "frais_livraison", "total", "reception", "reception_le", "probleme_message", "cree_le", "modifie_le",
    )

    def has_add_permission(self, request):
        return False  # les commandes viennent du site, pas de l'admin