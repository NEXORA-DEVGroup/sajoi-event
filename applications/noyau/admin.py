from django.contrib import admin

from .models import ParametresSite, Pays, SecteurLivraison, TarifLivraison, Ville, ZoneTarifaire


@admin.register(ZoneTarifaire)
class ZoneTarifaireAdmin(admin.ModelAdmin):
    list_display = ("nom", "code", "devise")


@admin.register(Pays)
class PaysAdmin(admin.ModelAdmin):
    list_display = ("nom", "code_iso", "continent", "zone_tarifaire", "actif")
    list_filter = ("continent", "zone_tarifaire", "actif")
    search_fields = ("nom", "code_iso")


class TarifLivraisonInline(admin.TabularInline):
    model = TarifLivraison
    extra = 1


class SecteurLivraisonInline(admin.TabularInline):
    model = SecteurLivraison
    extra = 3

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        # On ne propose que les paliers de la ville en cours de modification
        if db_field.name == "tarif":
            ville_id = request.resolver_match.kwargs.get("object_id")
            kwargs["queryset"] = TarifLivraison.objects.filter(ville_id=ville_id) if ville_id else TarifLivraison.objects.none()
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(Ville)
class VilleAdmin(admin.ModelAdmin):
    list_display = ("nom", "pays", "active")
    list_filter = ("pays", "active")
    search_fields = ("nom",)
    inlines = [TarifLivraisonInline, SecteurLivraisonInline]


@admin.register(ParametresSite)
class ParametresSiteAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not ParametresSite.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False