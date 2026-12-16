from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path("i18n/", include("django.conf.urls.i18n")),
    path("admin/", admin.site.urls),
    path("gestion/", include("applications.tableau_de_bord.urls")),
    path("comptes/", include("applications.comptes.urls")),
    path("abonnements/", include("applications.abonnements.urls")),
    path("paiements/", include("applications.paiements.urls")),
    path("catalogue/", include("applications.catalogue.urls")),
    path("", include("applications.personnalisation.urls")),
    path("", include("applications.commandes.urls")),
    path("", include("applications.noyau.urls")),
]

# Titres de l'administration
admin.site.site_title = "SAJOI Event"
admin.site.index_title = "Tableau de bord de l'administration"

# Pages d'erreur personnalisées (404 et 500)
handler404 = "applications.noyau.views.page_introuvable"
handler500 = "applications.noyau.views.erreur_serveur"

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
elif getattr(settings, "SERVIR_MEDIAS", False):
    # Démo Render : pas de nginx, Django sert lui-même les médias.
    urlpatterns += [
        re_path(rf"^{settings.MEDIA_URL.lstrip('/')}(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
    ]
