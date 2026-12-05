# Enregistrement des modèles de personnalisation dans l'admin Django
from django.contrib import admin

from .models import OptionGateau


@admin.register(OptionGateau)
class OptionGateauAdmin(admin.ModelAdmin):
    list_display = ("nom", "type", "actif", "ordre", "supplement")
    list_filter = ("type", "actif")
    list_editable = ("actif", "ordre")
    search_fields = ("nom",)