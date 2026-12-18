# Enregistrement des modèles de abonnements dans l'admin Django
from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from .models import (
    Abonnement, Avantage, DroitAvantage, Echeance, EcritureCips, FormuleAbonnement, PalierCips, ReglagesAbonnements,
    TirageAuSort,
)
from .services import marquer_payee


@admin.register(ReglagesAbonnements)
class ReglagesAbonnementsAdmin(ModelAdmin):
    def has_add_permission(self, request):
        return not ReglagesAbonnements.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


class AvantageInline(TabularInline):
    model = Avantage
    extra = 1


@admin.register(FormuleAbonnement)
class FormuleAbonnementAdmin(ModelAdmin):
    list_display = ("nom", "code", "active", "quota_partenaires", "personne_supplementaire_possible",
                    "tirage_au_sort_evenement", "ordre")
    list_editable = ("active", "ordre")
    inlines = [AvantageInline]


class EcheanceInline(TabularInline):
    model = Echeance
    extra = 0
    can_delete = False
    readonly_fields = ("rang", "date_echeance", "montant", "statut", "date_paiement", "mode_paiement", "reference")

    def has_add_permission(self, request, obj=None):
        return False


@admin.action(description="Marquer comme payée (active l'abonnement au premier paiement)")
def action_marquer_payee(modeladmin, request, queryset):
    for echeance in queryset:
        marquer_payee(echeance, mode="enregistré par l'équipe")
    modeladmin.message_user(request, f"{queryset.count()} échéance(s) enregistrée(s).")


@admin.register(Echeance)
class EcheanceAdmin(ModelAdmin):
    list_display = ("abonnement", "rang", "date_echeance", "montant", "statut", "date_paiement")
    list_filter = ("statut",)
    search_fields = ("abonnement__numero", "abonnement__client__email")
    actions = [action_marquer_payee]
    readonly_fields = ("abonnement", "rang", "date_echeance", "montant", "statut", "date_paiement",
                       "mode_paiement", "reference", "rappel_envoye_le")

    def has_add_permission(self, request):
        return False


class DroitAvantageInline(TabularInline):
    model = DroitAvantage
    extra = 0
    can_delete = False
    readonly_fields = ("avantage", "quantite_totale", "quantite_utilisee")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(PalierCips)
class PalierCipsAdmin(ModelAdmin):
    list_display = ("seuil", "parts")


@admin.register(EcritureCips)
class EcritureCipsAdmin(ModelAdmin):
    list_display = ("abonnement", "type", "base", "montant", "reference", "cree_le")
    list_filter = ("type",)
    search_fields = ("abonnement__numero", "reference")
    readonly_fields = ("abonnement", "type", "base", "montant", "reference", "cree_le")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Abonnement)
class AbonnementAdmin(ModelAdmin):
    list_display = ("numero", "client", "formule", "type", "rythme", "statut", "pays_service", "date_debut", "date_fin")
    list_filter = ("statut", "formule", "type", "rythme", "pays_service")
    search_fields = ("numero", "client__email", "client__first_name", "client__last_name")
    inlines = [EcheanceInline, DroitAvantageInline]
    readonly_fields = ("numero", "client", "formule", "type", "rythme", "pays_service", "zone_tarifaire",
                       "devise", "montant_echeance", "nom_beneficiaire", "conditions_acceptees_le", "cree_le")

    def has_add_permission(self, request):
        return False

@admin.register(TirageAuSort)
class TirageAuSortAdmin(ModelAdmin):
    list_display = ("annee", "abonnement", "participants", "tire_le", "note")
    readonly_fields = ("annee", "abonnement", "participants", "tire_le", "par")

    def has_add_permission(self, request):
        return False  # le tirage se fait depuis l'espace de gestion, pas à la main
