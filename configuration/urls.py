from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("i18n/", include("django.conf.urls.i18n")),
    path("admin/", admin.site.urls),
    path("gestion/", include("applications.tableau_de_bord.urls")),
    path("comptes/", include("applications.comptes.urls")),
    path("abonnements/", include("applications.abonnements.urls")),
    path("catalogue/", include("applications.catalogue.urls")),
    path("", include("applications.personnalisation.urls")),
    path("", include("applications.commandes.urls")),
    path("", include("applications.noyau.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)