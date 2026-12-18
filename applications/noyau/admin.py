from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from django.utils.html import format_html

from .models import DiapositiveAccueil, ParametresSite, Pays, SecteurLivraison, TarifLivraison, Ville, ZoneTarifaire


@admin.register(ZoneTarifaire)
class ZoneTarifaireAdmin(ModelAdmin):
    list_display = ("nom", "code", "devise", "seuil_livraison_gratuite")


@admin.register(Pays)
class PaysAdmin(ModelAdmin):
    list_display = ("nom", "code_iso", "continent", "zone_tarifaire", "actif")
    list_filter = ("continent", "zone_tarifaire", "actif")
    search_fields = ("nom", "code_iso")


class TarifLivraisonInline(TabularInline):
    model = TarifLivraison
    extra = 1


class SecteurLivraisonInline(TabularInline):
    model = SecteurLivraison
    extra = 3

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        # On ne propose que les paliers de la ville en cours de modification
        if db_field.name == "tarif":
            ville_id = request.resolver_match.kwargs.get("object_id")
            kwargs["queryset"] = TarifLivraison.objects.filter(ville_id=ville_id) if ville_id else TarifLivraison.objects.none()
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(Ville)
class VilleAdmin(ModelAdmin):
    list_display = ("nom", "pays", "active")
    list_filter = ("pays", "active")
    search_fields = ("nom",)
    inlines = [TarifLivraisonInline, SecteurLivraisonInline]


@admin.register(ParametresSite)
class ParametresSiteAdmin(ModelAdmin):
    def has_add_permission(self, request):
        return not ParametresSite.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(DiapositiveAccueil)
class DiapositiveAccueilAdmin(ModelAdmin):
    list_display = ("apercu", "legende", "lien", "ordre", "active")
    list_editable = ("ordre", "active")

    @admin.display(description="Aperçu")
    def apercu(self, diapo):
        return format_html('<img src="{}" alt="" style="height:48px;width:72px;object-fit:cover;border-radius:6px">', diapo.image.url) if diapo.image else "-"
