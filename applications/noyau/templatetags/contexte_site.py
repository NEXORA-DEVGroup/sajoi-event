from django import template

from applications.catalogue.models import Categorie
from applications.commandes.panier import Panier
from applications.noyau.contexte import pays_courant
from applications.noyau.models import ParametresSite, Pays

register = template.Library()

SYMBOLES = {"XOF": "FCFA", "CAD": "$ CA"}


@register.simple_tag(takes_context=True)
def contexte_site(context):
    """Les informations communes à toutes les pages : paramètres, menu, pays de livraison, panier."""
    request = context["request"]
    pays = pays_courant(request)
    return {
        "site": ParametresSite.charger(),
        "categories": Categorie.objects.filter(active=True),
        "pays": pays,
        "devise": pays.zone_tarifaire.devise if pays else "",
        "pays_actifs": Pays.objects.filter(actif=True),
        "nb_panier": Panier(request.session).nombre(),
    }


@register.filter
def symbole(devise):
    return SYMBOLES.get(devise, devise)