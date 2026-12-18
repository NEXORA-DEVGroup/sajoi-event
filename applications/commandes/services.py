from decimal import Decimal

from django.db import transaction

from applications.catalogue.selecteurs import prix_produit
from applications.personnalisation.calculs import calculer_prix_gateau
from applications.tarifs.selecteurs import TarifManquant, tarif_en_vigueur

from .models import Commande, HistoriqueStatut, LigneCommande


@transaction.atomic
def creer_commande(*, client, nom_client, pays_livraison, ville_livraison, adresse_livraison,
                   mode_paiement, lignes, telephone="", email="", date_evenement=None, note="",
                   secteur_livraison=None):
    """Crée une commande et fige les prix.

    `lignes` est une liste de dictionnaires :
      {"type": "produit", "produit": <Produit>, "quantite": 2}
      {"type": "gateau", "nb_parts": 20, "nb_etages": 2, "options": [<OptionGateau>, ...],
       "details": {"nom_sur_gateau": "Awa"}}
    Le prix dépend du pays de livraison. Lève ValueError ou TarifManquant si la commande est impossible.
    """
    if not lignes:
        raise ValueError("La commande est vide.")
    if not pays_livraison.actif:
        raise ValueError("SAJOI ne livre pas dans ce pays.")
    if ville_livraison.pays_id != pays_livraison.pk:
        raise ValueError("Cette ville n'appartient pas au pays choisi.")
    if not ville_livraison.active:
        raise ValueError("SAJOI n'est pas encore implantée dans cette ville.")

    # Si la ville a des quartiers, le client doit en choisir un : le quartier fixe les frais de livraison
    if ville_livraison.secteurs.filter(actif=True).exists():
        if (secteur_livraison is None or not secteur_livraison.actif
                or secteur_livraison.ville_id != ville_livraison.pk):
            raise ValueError("Choisissez le quartier de livraison.")
    else:
        secteur_livraison = None

    zone = pays_livraison.zone_tarifaire
    lignes_a_creer = []

    for ligne in lignes:
        if ligne["type"] == "produit":
            produit = ligne["produit"]
            quantite = ligne.get("quantite", 1)
            if not produit.disponible:
                raise ValueError(f"« {produit.nom} » n'est pas disponible.")
            if produit.suivre_stock and quantite > produit.quantite_en_stock:
                raise ValueError(f"Stock insuffisant pour « {produit.nom} ».")
            tarif = prix_produit(produit, zone)
            if tarif is None:
                raise TarifManquant(f"Pas de prix pour « {produit.nom} » dans la zone « {zone.nom} ».")
            lignes_a_creer.append({
                "produit": produit, "libelle": produit.nom, "quantite": quantite,
                "prix_unitaire": tarif.montant, "montant": tarif.montant * quantite,
                "details": ligne.get("details", {}),
            })
        elif ligne["type"] == "gateau":
            resultat = calculer_prix_gateau(
                zone, ligne["nb_parts"], ligne.get("nb_etages", 1), ligne.get("options", ())
            )
            details = dict(ligne.get("details", {}))
            details.update({
                "nb_parts": ligne["nb_parts"],
                "nb_etages": ligne.get("nb_etages", 1),
                "options": [o.nom for o in ligne.get("options", ())],
                "calcul": [
                    {"libelle": l["libelle"], "quantite": l["quantite"], "montant": str(l["montant"])}
                    for l in resultat["lignes"]
                ],
            })
            lignes_a_creer.append({
                "produit": None, "libelle": "Gâteau sur mesure", "quantite": 1,
                "prix_unitaire": resultat["total"], "montant": resultat["total"], "details": details,
            })
        else:
            raise ValueError(f"Type de ligne inconnu : {ligne['type']}")

    if secteur_livraison is not None:
        frais = secteur_livraison.tarif.frais
    else:
        frais_tarif = tarif_en_vigueur("livraison", zone)
        frais = frais_tarif.montant if frais_tarif else Decimal("0")
    sous_total = sum(l["montant"] for l in lignes_a_creer)
    offre = zone.offre_livraison(sous_total)
    if offre and offre["atteint"]:
        frais = Decimal("0")  # livraison offerte à partir du seuil fixé pour la zone
    total = sous_total + frais

    commande = Commande.objects.create(
        client=client, nom_client=nom_client, telephone=telephone, email=email,
        pays_livraison=pays_livraison, ville_livraison=ville_livraison,
        adresse_livraison=adresse_livraison, zone_tarifaire=zone, devise=zone.devise,
        secteur_livraison=secteur_livraison, secteur_nom=secteur_livraison.nom if secteur_livraison else "",
        mode_paiement=mode_paiement, date_evenement=date_evenement,
        frais_livraison=frais, total=total, note=note,
    )
    for l in lignes_a_creer:
        LigneCommande.objects.create(commande=commande, **l)
        produit = l["produit"]
        if produit is not None and produit.suivre_stock:
            produit.quantite_en_stock -= l["quantite"]
            produit.save(update_fields=["quantite_en_stock"])
    HistoriqueStatut.objects.create(commande=commande, statut=Commande.Statut.RECUE, par=client)
    return commande