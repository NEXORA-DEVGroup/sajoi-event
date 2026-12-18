# abonnements : services.py
import calendar
from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone

from applications.noyau.models import ParametresSite
from applications.notifications.services import envoyer_email_journalise
from applications.paiements.recus import envoyer_recu_echeance
from applications.tarifs.selecteurs import tarif_en_vigueur

from . import cips
from .models import Abonnement, DroitAvantage, Echeance, ReglagesAbonnements, UtilisationAvantage


def ajouter_mois(jour, nombre):
    """Ajoute des mois à une date en gardant un jour valide (31 janvier + 1 mois = 28 février)."""
    mois = jour.month - 1 + nombre
    annee, mois = jour.year + mois // 12, mois % 12 + 1
    return date(annee, mois, min(jour.day, calendar.monthrange(annee, mois)[1]))


def code_prix(formule, type_abonne, rythme):
    """Le code de l'article de prix (dans l'application tarifs) pour cette combinaison."""
    if type_abonne == Abonnement.Type.PARTENAIRE:
        suffixe = "partenaire-mois"
    else:
        suffixe = "an" if rythme == Abonnement.Rythme.ANNUEL else "mois"
    return f"abo-{formule.code}-{suffixe}"


def prix_abonnement(formule, type_abonne, rythme, zone, date_ref=None):
    """Le Tarif applicable, ou None si le prix n'est pas encore saisi pour cette zone."""
    return tarif_en_vigueur(code_prix(formule, type_abonne, rythme), zone, date_ref)


def _contacts():
    site = ParametresSite.charger()
    return " / ".join(x for x in (site.telephone_burkina, site.telephone_canada, site.email_contact) if x)


@transaction.atomic
def souscrire(*, client, formule, type_abonne, rythme, pays_service, nom_beneficiaire="",
             personne_supplementaire=""):
    """Enregistre un abonnement en attente du premier paiement, avec ses échéances.
    Lève ValueError avec un message lisible si la souscription est impossible."""
    if not formule.active:
        raise ValueError("Cette formule n'est plus proposée.")
    if not pays_service.actif:
        raise ValueError("SAJOI n'est pas disponible dans ce pays.")
    if Abonnement.objects.filter(client=client, statut__in=Abonnement.STATUTS_EN_COURS).exists():
        raise ValueError("Vous avez déjà un abonnement en cours.")

    if type_abonne == Abonnement.Type.PARTENAIRE:
        if not ReglagesAbonnements.charger().programme_partenaire_actif:
            raise ValueError("Le programme partenaire n'est pas encore ouvert.")
        rythme = Abonnement.Rythme.MENSUEL  # la cotisation partenaire se paie chaque mois
        if formule.quota_partenaires is not None:
            pris = Abonnement.objects.filter(
                formule=formule, type=Abonnement.Type.PARTENAIRE, statut__in=Abonnement.STATUTS_EN_COURS
            ).count()
            if pris >= formule.quota_partenaires:
                raise ValueError("Les places de lancement du programme partenaire sont toutes prises pour cette formule.")

    zone = pays_service.zone_tarifaire
    tarif = prix_abonnement(formule, type_abonne, rythme, zone)
    if tarif is None:
        raise ValueError("Cette formule n'est pas encore disponible pour ce pays.")

    maintenant = timezone.now()
    abonnement = Abonnement.objects.create(
        client=client, formule=formule, type=type_abonne, rythme=rythme,
        pays_service=pays_service, zone_tarifaire=zone, devise=zone.devise,
        montant_echeance=tarif.montant, nom_beneficiaire=nom_beneficiaire,
        personne_supplementaire=personne_supplementaire if formule.personne_supplementaire_possible else "",
        conditions_acceptees_le=maintenant,
    )
    nombre = 1 if rythme == Abonnement.Rythme.ANNUEL else 12
    aujourdhui = timezone.localdate()
    for rang in range(1, nombre + 1):
        Echeance.objects.create(
            abonnement=abonnement, rang=rang, montant=tarif.montant,
            date_echeance=ajouter_mois(aujourdhui, rang - 1),
        )
    transaction.on_commit(lambda: _prevenir_souscription(abonnement, nombre))
    return abonnement


def _prevenir_souscription(abonnement, nombre):
    client = abonnement.client
    prenom = client.first_name or "Bonjour"
    if client.email:
        envoyer_email_journalise(
            client.email, f"Votre abonnement {abonnement.numero} est enregistré",
            f"Bonjour {prenom},\n\nVotre abonnement {abonnement.formule.nom} ({abonnement.get_rythme_display().lower()}) "
            f"est enregistré : {nombre} échéance(s) de {abonnement.montant_echeance:.0f} {abonnement.devise}. "
            f"Il sera activé dès réception du premier paiement. Pour payer, contactez-nous : {_contacts()}.\n\n"
            "L'équipe SAJOI Event",
            "abonnement_enregistre",
        )
    equipe = ParametresSite.charger().email_contact
    if equipe:
        envoyer_email_journalise(
            equipe, f"Nouvel abonnement {abonnement.numero}",
            f"{client.get_full_name() or client.email} a souscrit à {abonnement.formule.nom} "
            f"({abonnement.get_type_display()}, {abonnement.get_rythme_display().lower()}) pour {abonnement.pays_service}. "
            "En attente du premier paiement.",
            "abonnement_enregistre",
        )


@transaction.atomic
def marquer_payee(echeance, mode="", reference=""):
    """Enregistre un paiement. Le premier paiement active l'abonnement ; un paiement en retard le réactive."""
    if echeance.statut == Echeance.Statut.PAYEE:
        return echeance
    echeance.statut = Echeance.Statut.PAYEE
    echeance.date_paiement = timezone.now()
    echeance.mode_paiement = mode
    echeance.reference = reference
    echeance.save(update_fields=["statut", "date_paiement", "mode_paiement", "reference"])
    cips.enregistrer_cotisation(echeance)
    envoyer_recu_echeance(echeance)  # seulement pour un paiement en ligne ; sans effet sinon

    abonnement = echeance.abonnement
    if abonnement.statut == Abonnement.Statut.EN_ATTENTE:
        _activer(abonnement, timezone.localdate())
    elif abonnement.statut == Abonnement.Statut.SUSPENDU:
        if not abonnement.echeances.filter(statut=Echeance.Statut.EN_RETARD).exists():
            abonnement.statut = Abonnement.Statut.ACTIF
            abonnement.save(update_fields=["statut"])
    return echeance


def _activer(abonnement, debut):
    abonnement.statut = Abonnement.Statut.ACTIF
    abonnement.date_debut = debut
    abonnement.date_fin = ajouter_mois(debut, 12)
    abonnement.save(update_fields=["statut", "date_debut", "date_fin"])
    creer_droits(abonnement)
    # Les échéances suivantes se comptent à partir du jour de l'activation
    for echeance in abonnement.echeances.exclude(statut=Echeance.Statut.PAYEE):
        echeance.date_echeance = ajouter_mois(debut, echeance.rang - 1)
        echeance.save(update_fields=["date_echeance"])
    client = abonnement.client
    if client.email:
        transaction.on_commit(lambda: envoyer_email_journalise(
            client.email, f"Votre abonnement {abonnement.numero} est actif",
            f"Bonjour {client.first_name or ''},\n\nVotre abonnement {abonnement.formule.nom} est actif "
            f"jusqu'au {abonnement.date_fin:%d/%m/%Y}. Merci de votre confiance.\n\nL'équipe SAJOI Event",
            "abonnement_actif",
        ))


def creer_droits(abonnement):
    """Crée les droits d'utilisation des avantages chiffrés de la formule (une seule fois par abonnement)."""
    for avantage in abonnement.formule.avantages.filter(quantite_par_an__isnull=False):
        DroitAvantage.objects.get_or_create(
            abonnement=abonnement, avantage=avantage, defaults={"quantite_totale": avantage.quantite_par_an}
        )


@transaction.atomic
def utiliser_droit(droit, par=None, note=""):
    """Enregistre une utilisation d'un avantage. Lève ValueError si l'abonnement n'est pas actif ou si le droit est épuisé."""
    droit = DroitAvantage.objects.select_for_update().select_related("abonnement").get(pk=droit.pk)
    if droit.abonnement.statut != Abonnement.Statut.ACTIF:
        raise ValueError("L'abonnement n'est pas actif.")
    if droit.restant <= 0:
        raise ValueError("Cet avantage est déjà entièrement utilisé.")
    droit.quantite_utilisee += 1
    droit.save(update_fields=["quantite_utilisee"])
    return UtilisationAvantage.objects.create(droit=droit, par=par, note=note)


def marquer_retards(aujourdhui=None, jours_de_grace=None):
    """À lancer chaque jour : passe les échéances dépassées en retard, suspend les abonnements concernés
    et termine ceux qui sont arrivés au bout. Renvoie (échéances en retard, abonnements suspendus, abonnements terminés)."""
    aujourdhui = aujourdhui or timezone.localdate()
    if jours_de_grace is None:
        jours_de_grace = ReglagesAbonnements.charger().jours_de_grace
    limite = aujourdhui - timedelta(days=jours_de_grace)

    en_retard = Echeance.objects.filter(
        statut=Echeance.Statut.A_PAYER, date_echeance__lt=limite,
        abonnement__statut__in=[Abonnement.Statut.ACTIF, Abonnement.Statut.SUSPENDU],
    )
    abonnements_ids = list(en_retard.values_list("abonnement_id", flat=True).distinct())
    nb_retards = en_retard.update(statut=Echeance.Statut.EN_RETARD)
    suspendus = Abonnement.objects.filter(pk__in=abonnements_ids, statut=Abonnement.Statut.ACTIF).update(
        statut=Abonnement.Statut.SUSPENDU
    )
    termines = Abonnement.objects.filter(
        statut=Abonnement.Statut.ACTIF, date_fin__lt=aujourdhui
    ).exclude(echeances__statut__in=[Echeance.Statut.A_PAYER, Echeance.Statut.EN_RETARD]).update(
        statut=Abonnement.Statut.TERMINE
    )
    cips.appliquer_remises_a_zero(aujourdhui)
    return nb_retards, suspendus, termines


def envoyer_rappels(jours=3, aujourdhui=None):
    """Rappelle par email les échéances des abonnements actifs qui arrivent dans les prochains jours."""
    aujourdhui = aujourdhui or timezone.localdate()
    a_rappeler = Echeance.objects.filter(
        statut=Echeance.Statut.A_PAYER, rappel_envoye_le__isnull=True,
        date_echeance__gte=aujourdhui, date_echeance__lte=aujourdhui + timedelta(days=jours),
        abonnement__statut=Abonnement.Statut.ACTIF,
    ).select_related("abonnement__client", "abonnement__formule")
    envoyes = 0
    for echeance in a_rappeler:
        client = echeance.abonnement.client
        if not client.email:
            continue
        envoyer_email_journalise(
            client.email, f"Rappel : échéance du {echeance.date_echeance:%d/%m/%Y}",
            f"Bonjour {client.first_name or ''},\n\nVotre échéance de {echeance.montant:.0f} {echeance.abonnement.devise} "
            f"pour l'abonnement {echeance.abonnement.numero} est à payer avant le {echeance.date_echeance:%d/%m/%Y}. "
            f"Contactez-nous pour régler : {_contacts()}.\n\nL'équipe SAJOI Event",
            "rappel_echeance",
        )
        echeance.rappel_envoye_le = timezone.now()
        echeance.save(update_fields=["rappel_envoye_le"])
        envoyes += 1
    return envoyes