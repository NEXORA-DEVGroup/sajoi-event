from .models import Commande

TEXTES = {"fait": "Terminé", "en_cours": "Étape actuelle", "a_venir": "À venir"}


def etapes_suivi(commande):
    """Les 4 étapes du suivi avec leur état, ou une liste vide si la commande est annulée."""
    if commande.statut == Commande.Statut.ANNULEE:
        return []
    position = Commande.ETAPES.index(commande.statut)
    etapes = []
    for i, code in enumerate(Commande.ETAPES):
        etat = "fait" if i < position else ("en_cours" if i == position else "a_venir")
        etapes.append({"nom": Commande.Statut(code).label, "etat": etat, "texte": TEXTES[etat]})
    return etapes