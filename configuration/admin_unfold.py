# Réglages de l'habillage de l'administration (django-unfold)
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _


def tableau_de_bord(request, contexte):
    """Chiffres clés affichés en haut de l'accueil de l'administration."""
    from applications.abonnements.models import Abonnement
    from applications.commandes.models import Commande
    from applications.personnalisation.models import DemandeDecoration

    en_cours = Commande.objects.exclude(statut__in=[Commande.Statut.LIVREE, Commande.Statut.ANNULEE])
    contexte["chiffres"] = [
        {"titre": "Commandes à traiter", "valeur": en_cours.count(), "lien": reverse_lazy("admin:commandes_commande_changelist")},
        {"titre": "Demandes de décoration à étudier",
         "valeur": DemandeDecoration.objects.filter(statut=DemandeDecoration.Statut.NOUVELLE).count(),
         "lien": reverse_lazy("admin:personnalisation_demandedecoration_changelist")},
        {"titre": "Abonnements actifs",
         "valeur": Abonnement.objects.filter(statut=Abonnement.Statut.ACTIF).count(),
         "lien": reverse_lazy("admin:abonnements_abonnement_changelist")},
        {"titre": "Abonnements suspendus",
         "valeur": Abonnement.objects.filter(statut=Abonnement.Statut.SUSPENDU).count(),
         "lien": reverse_lazy("admin:abonnements_abonnement_changelist")},
    ]
    contexte["dernieres_commandes"] = Commande.objects.order_by("-id")[:8]
    return contexte


def _lien(titre, icone, nom):
    return {"title": _(titre), "icon": icone, "link": reverse_lazy(f"admin:{nom}_changelist")}


UNFOLD = {
    "SITE_TITLE": "SAJOI Event",
    "SITE_HEADER": "SAJOI Event",
    "SITE_SUBHEADER": "Administration",
    "SITE_URL": "/",
    "BORDER_RADIUS": "10px",
    "DASHBOARD_CALLBACK": "configuration.admin_unfold.tableau_de_bord",
    "COLORS": {
        "primary": {
            "50": "oklch(96% .02 295)", "100": "oklch(93% .04 295)", "200": "oklch(87% .08 295)",
            "300": "oklch(78% .13 295)", "400": "oklch(68% .18 295)", "500": "oklch(57% .21 292)",
            "600": "oklch(48% .22 290)", "700": "oklch(41% .2 290)", "800": "oklch(34% .17 290)",
            "900": "oklch(28% .13 290)", "950": "oklch(21% .1 290)",
        },
    },
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": False,
        "navigation": [
            {
                "title": _("Ventes"),
                "separator": True,
                "items": [
                    _lien("Commandes", "shopping_bag", "commandes_commande"),
                    _lien("Demandes de décoration", "palette", "personnalisation_demandedecoration"),
                    _lien("Paiements", "payments", "paiements_paiement"),
                ],
            },
            {
                "title": _("Catalogue"),
                "separator": True,
                "items": [
                    _lien("Produits", "inventory_2", "catalogue_produit"),
                    _lien("Catégories", "category", "catalogue_categorie"),
                    _lien("Options gâteau", "cake", "personnalisation_optiongateau"),
                    _lien("Prix", "sell", "tarifs_tarif"),
                    _lien("Articles tarifaires", "price_change", "tarifs_articletarifaire"),
                ],
            },
            {
                "title": _("Abonnements et CIPS"),
                "separator": True,
                "items": [
                    _lien("Abonnements", "card_membership", "abonnements_abonnement"),
                    _lien("Échéances", "event_repeat", "abonnements_echeance"),
                    _lien("Formules", "workspace_premium", "abonnements_formuleabonnement"),
                    _lien("Paliers CIPS", "stairs", "abonnements_paliercips"),
                    _lien("Écritures CIPS", "receipt_long", "abonnements_ecriturecips"),
                    _lien("Réglages", "tune", "abonnements_reglagesabonnements"),
                ],
            },
            {
                "title": _("Site"),
                "separator": True,
                "items": [
                    _lien("Paramètres du site", "settings", "noyau_parametressite"),
                    _lien("Pays", "public", "noyau_pays"),
                    _lien("Villes et livraison", "local_shipping", "noyau_ville"),
                    _lien("Zones tarifaires", "map", "noyau_zonetarifaire"),
                    _lien("Messages automatiques", "mail", "notifications_messagemodele"),
                    _lien("Journal des messages", "history", "notifications_journalmessage"),
                ],
            },
            {
                "title": _("Comptes"),
                "separator": True,
                "items": [
                    _lien("Utilisateurs", "group", "comptes_user"),
                    _lien("Groupes", "admin_panel_settings", "auth_group"),
                ],
            },
        ],
    },
}
