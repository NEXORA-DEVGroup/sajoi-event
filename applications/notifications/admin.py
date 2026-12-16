# Enregistrement des modèles de notifications dans l'admin Django
from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import JournalMessage, MessageModele


@admin.register(MessageModele)
class MessageModeleAdmin(ModelAdmin):
    list_display = ("evenement", "canal", "sujet", "actif")
    list_filter = ("canal", "actif")
    list_editable = ("actif",)


@admin.register(JournalMessage)
class JournalMessageAdmin(ModelAdmin):
    list_display = ("cree_le", "commande", "canal", "destinataire", "statut")
    list_filter = ("statut", "canal", "evenement")
    search_fields = ("destinataire", "commande__numero")
    readonly_fields = [f.name for f in JournalMessage._meta.fields]

    def has_add_permission(self, request):
        return False