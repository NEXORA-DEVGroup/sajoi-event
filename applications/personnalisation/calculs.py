# personnalisation : calculators.py
from applications.tarifs.selecteurs import prix_ou_erreur

CODE_PART = "gateau_part"
CODE_ETAGE_SUPP = "gateau_etage_supp"


def calculer_prix_gateau(zone, nb_parts, nb_etages=1, options=(), date_ref=None):
    """Prix d'un gâteau sur mesure dans une zone de prix.

    Total = parts x prix par part + étages supplémentaires x supplément par étage
            + suppléments des options choisies (goût, garniture...).
    Lève TarifManquant si un prix n'est pas encore saisi dans l'admin.
    """
    if nb_parts < 1 or nb_etages < 1:
        raise ValueError("Il faut au moins 1 part et 1 étage.")

    lignes = []

    prix_part = prix_ou_erreur(CODE_PART, zone, date_ref)
    lignes.append(
        {"libelle": "Parts", "quantite": nb_parts, "prix_unitaire": prix_part,
         "montant": prix_part * nb_parts}
    )

    if nb_etages > 1:
        supp = prix_ou_erreur(CODE_ETAGE_SUPP, zone, date_ref)
        n = nb_etages - 1
        lignes.append(
            {"libelle": "Étages supplémentaires", "quantite": n, "prix_unitaire": supp,
             "montant": supp * n}
        )

    for option in options:
        if option.supplement_id:
            prix = prix_ou_erreur(option.supplement.code, zone, date_ref)
            lignes.append(
                {"libelle": option.nom, "quantite": 1, "prix_unitaire": prix, "montant": prix}
            )

    total = sum(ligne["montant"] for ligne in lignes)
    return {"lignes": lignes, "total": total, "devise": zone.devise}