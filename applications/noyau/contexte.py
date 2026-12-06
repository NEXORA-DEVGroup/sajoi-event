from .models import Pays


def pays_courant(request):
    """Le pays de livraison choisi par le visiteur (Burkina Faso par défaut). Il fixe la zone de prix."""
    pays_actifs = Pays.objects.filter(actif=True).select_related("zone_tarifaire")
    code = request.session.get("pays_code")
    pays = pays_actifs.filter(code_iso=code).first() if code else None
    return pays or pays_actifs.filter(code_iso="BF").first() or pays_actifs.first()


def zone_courante(request):
    pays = pays_courant(request)
    return pays.zone_tarifaire if pays else None