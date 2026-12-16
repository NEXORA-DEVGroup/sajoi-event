# Enregistrement des modèles de paiements dans l'admin Django
from django.contrib import admin
from unfold.admin import ModelAdmin

from django.urls import reverse
from django.utils.html import format_html

from .models import MoyenPaiement, Paiement
from .recus import eligible_commande, envoyer_recu_commande


@admin.register(MoyenPaiement)
class MoyenPaiementAdmin(ModelAdmin):
    list_display = ("code", "actif", "ordre")
    list_editable = ("actif", "ordre")


@admin.register(Paiement)
class PaiementAdmin(ModelAdmin):
    list_display = ("commande", "mode", "montant", "devise", "statut", "cree_le", "recu")
    actions = ["renvoyer_recu"]
    list_filter = ("statut", "mode", "devise")
    search_fields = ("commande__numero", "reference_externe")
    readonly_fields = ("commande", "mode", "montant", "devise", "reference_externe", "details", "cree_le", "modifie_le")

    @admin.display(description="Reçu")
    def recu(self, paiement):
        if not eligible_commande(paiement):
            return "-"
        return format_html('<a href="{}">PDF</a>', reverse("paiements:recu_commande", args=[paiement.commande.numero]))

    @admin.action(description="Renvoyer le reçu PDF par email au client")
    def renvoyer_recu(self, request, queryset):
        envoyes = sum(1 for p in queryset if envoyer_recu_commande(p))
        self.message_user(request, f"{envoyes} reçu(s) envoyé(s) sur {queryset.count()} paiement(s) sélectionné(s). "
                                   "Seuls les paiements en ligne réussis, avec une adresse email, ont un reçu.")

    def has_add_permission(self, request):
        return False