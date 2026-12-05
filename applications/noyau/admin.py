# Enregistrement des modèles de noyau dans l'admin Django
from django.contrib import admin

from .models import ParametresSite, Pays, Ville, ZoneTarifaire


@admin.register(ZoneTarifaire)
class ZoneTarifaireAdmin(admin.ModelAdmin):
    list_display = ("nom", "code", "devise")


@admin.register(Pays)
class PaysAdmin(admin.ModelAdmin):
    list_display = ("nom", "code_iso", "continent", "zone_tarifaire", "actif")
    list_filter = ("continent", "zone_tarifaire", "actif")
    search_fields = ("nom", "code_iso")


@admin.register(Ville)
class VilleAdmin(admin.ModelAdmin):
    list_display = ("nom", "pays", "active")
    list_filter = ("pays", "active")
    search_fields = ("nom",)


@admin.register(ParametresSite)
class ParametresSiteAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not ParametresSite.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False