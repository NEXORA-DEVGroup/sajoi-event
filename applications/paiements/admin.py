# Enregistrement des modèles de paiements dans l'admin Django
from django.contrib import admin

from .models import MoyenPaiement, Paiement


@admin.register(MoyenPaiement)
class MoyenPaiementAdmin(admin.ModelAdmin):
    list_display = ("code", "actif", "ordre")
    list_editable = ("actif", "ordre")


@admin.register(Paiement)
class PaiementAdmin(admin.ModelAdmin):
    list_display = ("commande", "mode", "montant", "devise", "statut", "cree_le")
    list_filter = ("statut", "mode", "devise")
    search_fields = ("commande__numero", "reference_externe")
    readonly_fields = ("commande", "mode", "montant", "devise", "reference_externe", "details", "cree_le", "modifie_le")

    def has_add_permission(self, request):
        return False