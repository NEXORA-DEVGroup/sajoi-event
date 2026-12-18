from .models import Commande

TEXTES = {"fait": "Terminé", "en_cours": "Étape actuelle", "a_venir": "À venir"}


def etapes_suivi(commande):
    """Les 4 étapes du suivi avec leur état et la date où elles ont été atteintes, ou une liste vide si la commande est annulée."""
    if commande.statut == Commande.Statut.ANNULEE:
        return []
    dates = {}
    for h in commande.historique.order_by("date"):
        dates.setdefault(h.statut, h.date)
    # Une commande livrée est terminée : ses 4 étapes sont faites
    position = len(Commande.ETAPES) if commande.statut == Commande.Statut.LIVREE else Commande.ETAPES.index(commande.statut)
    etapes = []
    for i, code in enumerate(Commande.ETAPES):
        etat = "fait" if i < position else ("en_cours" if i == position else "a_venir")
        etapes.append({"nom": Commande.Statut(code).label, "etat": etat, "texte": TEXTES[etat], "date": dates.get(code)})
    return etapes


def date_livraison(commande):
    """Quand la commande a été livrée (None tant qu'elle ne l'est pas)."""
    if commande.statut != Commande.Statut.LIVREE:
        return None
    h = commande.historique.filter(statut=Commande.Statut.LIVREE).order_by("date").first()
    return h.date if h else None
