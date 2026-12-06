# paiements : fournisseurs/__init__.py
from .carte import FournisseurCarte
from .mobile_money import FournisseurMobileMoney
from .paiement_livraison import FournisseurLivraison

FOURNISSEURS = {
    "carte": FournisseurCarte,
    "mobile_money": FournisseurMobileMoney,
    "livraison": FournisseurLivraison,
}


def obtenir_fournisseur(code):
    return FOURNISSEURS[code]()