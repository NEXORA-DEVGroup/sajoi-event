# Enregistrement des modèles de personnalisation dans l'admin Django
from django.contrib import admin
from django.utils.html import format_html
from unfold.admin import ModelAdmin, TabularInline

from .models import DemandeDecoration, OptionGateau, PhotoDecoration


@admin.register(OptionGateau)
class OptionGateauAdmin(ModelAdmin):
    list_display = ("nom", "type", "actif", "ordre", "supplement")
    list_filter = ("type", "actif")
    list_editable = ("actif", "ordre")
    search_fields = ("nom",)


class PhotoDecorationInline(TabularInline):
    model = PhotoDecoration
    extra = 0
    can_delete = False
    readonly_fields = ("apercu",)
    fields = ("apercu",)

    @admin.display(description="Photo")
    def apercu(self, obj):
        if not obj.pk:
            return "-"
        return format_html('<a href="{0}" target="_blank"><img src="{0}" style="max-height:120px"></a>', obj.image.url)

    def has_add_permission(self, request, obj=None):
        return False


def _statut(code):
    def action(modeladmin, request, queryset):
        modeladmin.message_user(request, f"{queryset.update(statut=code)} demande(s) mise(s) à jour.")
    action.__name__ = f"statut_{code}"
    return action


passer_en_etude = admin.action(description="Passer en étude")(_statut("en_etude"))
marquer_devis_envoye = admin.action(description="Marquer le devis comme envoyé")(_statut("devis_envoye"))
marquer_acceptee = admin.action(description="Marquer comme acceptée")(_statut("acceptee"))
marquer_refusee = admin.action(description="Marquer comme refusée")(_statut("refusee"))


@admin.register(DemandeDecoration)
class DemandeDecorationAdmin(ModelAdmin):
    list_display = ("numero", "genre", "nom_client", "type_evenement", "date_evenement", "ville", "statut", "devis_montant", "cree_le")
    list_filter = ("genre", "statut", "type_evenement", "pays")
    search_fields = ("numero", "nom_client", "telephone", "email")
    date_hierarchy = "cree_le"
    inlines = [PhotoDecorationInline]
    actions = [passer_en_etude, marquer_devis_envoye, marquer_acceptee, marquer_refusee]
    # L'équipe ne modifie que le suivi : statut, montant du devis, note interne.
    readonly_fields = (
        "numero", "genre", "destinataire", "client", "nom_client", "telephone", "email", "type_evenement", "date_evenement",
        "pays", "ville", "adresse_lieu", "devise", "longueur_m", "largeur_m", "hauteur_m",
        "style", "couleurs", "budget_indicatif", "idees", "cree_le", "modifie_le",
    )

    def has_add_permission(self, request):
        return False