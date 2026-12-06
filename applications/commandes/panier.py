from decimal import Decimal

from applications.catalogue.models import Produit
from applications.catalogue.selecteurs import prix_produit
from applications.personnalisation.calculs import calculer_prix_gateau
from applications.personnalisation.models import OptionGateau
from applications.tarifs.selecteurs import TarifManquant

CLE = "panier"
MAX_QUANTITE = 99


class Panier:
    """Le panier du visiteur, gardé dans sa session. Il ne contient que des choix, jamais de prix :
    les prix sont recalculés à chaque affichage selon le pays de livraison."""

    def __init__(self, session):
        self.session = session
        self.lignes = session.setdefault(CLE, [])

    def _sauver(self):
        self.session[CLE] = self.lignes
        self.session.modified = True

    def ajouter_produit(self, produit_id, quantite=1, details=None):
        """Un produit sans personnalisation s'ajoute à la ligne existante. Un produit personnalisé
        (nom à inscrire, modèle) forme toujours sa propre ligne."""
        quantite = max(1, min(int(quantite), MAX_QUANTITE))
        details = {cle: valeur for cle, valeur in (details or {}).items() if valeur}
        if not details:
            for ligne in self.lignes:
                if ligne["type"] == "produit" and ligne["produit_id"] == produit_id and not ligne.get("details"):
                    ligne["quantite"] = min(ligne["quantite"] + quantite, MAX_QUANTITE)
                    self._sauver()
                    return
        self.lignes.append({"type": "produit", "produit_id": produit_id, "quantite": quantite, "details": details})
        self._sauver()

    def ajouter_gateau(self, nb_parts, nb_etages, options_ids, details=None):
        self.lignes.append({
            "type": "gateau", "nb_parts": int(nb_parts), "nb_etages": int(nb_etages),
            "options_ids": list(options_ids), "details": details or {},
        })
        self._sauver()

    def retirer(self, index):
        if 0 <= index < len(self.lignes):
            self.lignes.pop(index)
            self._sauver()

    def vider(self):
        self.lignes = []
        self._sauver()

    def nombre(self):
        return sum(l.get("quantite", 1) for l in self.lignes)

    def detailler(self, zone):
        """Renvoie (lignes détaillées, total) avec les prix de la zone. Une ligne impossible porte une erreur."""
        resultat, total = [], Decimal("0")
        for index, ligne in enumerate(self.lignes):
            try:
                if ligne["type"] == "produit":
                    produit = Produit.objects.get(pk=ligne["produit_id"], actif=True)
                    tarif = prix_produit(produit, zone)
                    if tarif is None:
                        raise TarifManquant()
                    entree = {
                        "type": "produit", "produit": produit, "libelle": produit.nom,
                        "quantite": ligne["quantite"], "prix_unitaire": tarif.montant,
                        "montant": tarif.montant * ligne["quantite"], "details": ligne.get("details", {}),
                    }
                else:
                    options = list(OptionGateau.objects.filter(pk__in=ligne["options_ids"]))
                    calcul = calculer_prix_gateau(zone, ligne["nb_parts"], ligne["nb_etages"], options)
                    entree = {
                        "type": "gateau", "libelle": "Gâteau sur mesure", "quantite": 1,
                        "nb_parts": ligne["nb_parts"], "nb_etages": ligne["nb_etages"],
                        "options": options, "details": ligne.get("details", {}),
                        "prix_unitaire": calcul["total"], "montant": calcul["total"],
                    }
                entree["erreur"] = ""
                total += entree["montant"]
            except (Produit.DoesNotExist, TarifManquant, ValueError):
                entree = {
                    "type": ligne["type"], "libelle": "Article indisponible", "quantite": ligne.get("quantite", 1),
                    "prix_unitaire": None, "montant": Decimal("0"),
                    "erreur": "Cet article n'est pas disponible, ou son prix n'est pas défini pour ce pays.",
                }
            entree["index"] = index
            resultat.append(entree)
        return resultat, total

    @staticmethod
    def lignes_pour_commande(lignes_detaillees):
        """Transforme le panier détaillé au format attendu par creer_commande."""
        lignes = []
        for d in lignes_detaillees:
            if d["type"] == "produit":
                lignes.append({"type": "produit", "produit": d["produit"], "quantite": d["quantite"],
                               "details": d.get("details", {})})
            else:
                lignes.append({"type": "gateau", "nb_parts": d["nb_parts"], "nb_etages": d["nb_etages"],
                               "options": d["options"], "details": d["details"]})
        return lignes