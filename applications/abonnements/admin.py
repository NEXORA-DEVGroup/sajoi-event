# Enregistrement des modèles de abonnements dans l'admin Django
from django.contrib import admin

from .models import Abonnement, Avantage, Echeance, FormuleAbonnement, ReglagesAbonnements
from .services import marquer_payee


@admin.register(ReglagesAbonnements)
class ReglagesAbonnementsAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not ReglagesAbonnements.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


class AvantageInline(admin.TabularInline):
    model = Avantage
    extra = 1


@admin.register(FormuleAbonnement)
class FormuleAbonnementAdmin(admin.ModelAdmin):
    list_display = ("nom", "code", "active", "quota_partenaires", "ordre")
    list_editable = ("active", "ordre")
    inlines = [AvantageInline]


class EcheanceInline(admin.TabularInline):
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
class EcheanceAdmin(admin.ModelAdmin):
    list_display = ("abonnement", "rang", "date_echeance", "montant", "statut", "date_paiement")
    list_filter = ("statut",)
    search_fields = ("abonnement__numero", "abonnement__client__email")
    actions = [action_marquer_payee]
    readonly_fields = ("abonnement", "rang", "date_echeance", "montant", "statut", "date_paiement",
                       "mode_paiement", "reference", "rappel_envoye_le")

    def has_add_permission(self, request):
        return False


@admin.register(Abonnement)
class AbonnementAdmin(admin.ModelAdmin):
    list_display = ("numero", "client", "formule", "type", "rythme", "statut", "pays_service", "date_debut", "date_fin")
    list_filter = ("statut", "formule", "type", "rythme", "pays_service")
    search_fields = ("numero", "client__email", "client__first_name", "client__last_name")
    inlines = [EcheanceInline]
    readonly_fields = ("numero", "client", "formule", "type", "rythme", "pays_service", "zone_tarifaire",
                       "devise", "montant_echeance", "nom_beneficiaire", "conditions_acceptees_le", "cree_le")

    def has_add_permission(self, request):
        return False