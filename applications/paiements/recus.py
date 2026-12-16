"""Reçus de paiement en PDF, pour les clients qui paient en ligne (carte ou Mobile Money).

Un reçu existe seulement pour un paiement en ligne réussi. Le paiement à la livraison n'en a pas :
l'équipe remet son propre justificatif sur place. Les polices intégrées de reportlab suffisent
(pas de fichier de police à installer).
"""
import io
from decimal import Decimal

from django.core.mail import EmailMessage
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from applications.noyau.models import ParametresSite

MODES_EN_LIGNE = ("carte", "mobile_money")
LIBELLES_MODES = {"carte": "Carte Visa", "mobile_money": "Mobile Money"}
VIOLET = colors.HexColor("#4B2D8F")
TEINTE = colors.HexColor("#EFEAFD")
GRIS = colors.HexColor("#5E5578")


def _montant(valeur, devise):
    symbole = {"XOF": "FCFA", "CAD": "$ CA"}.get(devise, devise)
    entier = Decimal(valeur).quantize(Decimal("1"))
    return f"{entier:,}".replace(",", " ") + f" {symbole}"


def _echapper(texte):
    return str(texte or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _styles():
    base = getSampleStyleSheet()["Normal"]
    return {
        "normal": ParagraphStyle("n", parent=base, fontName="Helvetica", fontSize=10, leading=14),
        "petit": ParagraphStyle("p", parent=base, fontName="Helvetica", fontSize=8.5, leading=11, textColor=GRIS),
        "titre": ParagraphStyle("t", parent=base, fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=VIOLET),
        "gras": ParagraphStyle("g", parent=base, fontName="Helvetica-Bold", fontSize=10, leading=14),
        "total": ParagraphStyle("to", parent=base, fontName="Helvetica-Bold", fontSize=13, leading=16),
        "total_droite": ParagraphStyle("td", parent=base, fontName="Helvetica-Bold", fontSize=13, leading=16, alignment=2),
    }


def eligible_commande(paiement):
    from applications.paiements.models import Paiement

    return paiement.statut == Paiement.Statut.REUSSI and paiement.mode in MODES_EN_LIGNE


def eligible_echeance(echeance):
    return echeance.statut == "payee" and echeance.mode_paiement in MODES_EN_LIGNE


def paiement_pour_recu(commande):
    """Le dernier paiement en ligne réussi de la commande, ou None."""
    for paiement in commande.paiements.all():  # déjà trié du plus récent au plus ancien
        if eligible_commande(paiement):
            return paiement
    return None


def numero_recu_commande(paiement):
    return f"REC-{paiement.cree_le:%Y}-{paiement.pk:06d}"


def numero_recu_echeance(echeance):
    date = echeance.date_paiement or timezone.now()
    return f"REC-A{date:%Y}-{echeance.pk:06d}"


def _construire(numero, date, client_lignes, lignes, total_ligne, mode, reference, note):
    site = ParametresSite.charger()
    s = _styles()
    tampon = io.BytesIO()
    doc = SimpleDocTemplate(
        tampon, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
        title=f"Reçu {numero}", author=site.nom_site,
    )
    el = []

    # En-tête : l'entreprise à gauche, le titre à droite
    entreprise = [Paragraph(f"<b>{_echapper(site.raison_sociale or site.nom_site)}</b>", s["normal"])]
    for texte in (
        site.forme_juridique, site.adresse,
        f"Burkina Faso : {site.telephone_burkina}" if site.telephone_burkina else "",
        f"Canada : {site.telephone_canada}" if site.telephone_canada else "",
        site.email_contact,
        f"RCCM / NEQ : {site.numero_registre}" if site.numero_registre else "",
        f"IFU : {site.numero_fiscal}" if site.numero_fiscal else "",
    ):
        if texte:
            entreprise.append(Paragraph(_echapper(texte), s["petit"]))
    titre = [Paragraph("REÇU DE PAIEMENT", s["titre"]), Paragraph(f"N° {numero}", s["gras"]),
             Paragraph(f"Date : {date:%d/%m/%Y}", s["normal"])]
    entete = Table([[entreprise, titre]], colWidths=[95 * mm, 75 * mm])
    entete.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (1, 0), (1, 0), "RIGHT")]))
    el += [entete, Spacer(1, 8 * mm)]

    # Client
    el.append(Paragraph("<b>Reçu de</b>", s["normal"]))
    for texte in client_lignes:
        if texte:
            el.append(Paragraph(_echapper(texte), s["normal"]))
    el.append(Spacer(1, 6 * mm))

    # Détail
    donnees = [["Désignation", "Qté", "Prix unitaire", "Montant"]] + lignes
    tableau = Table(donnees, colWidths=[85 * mm, 15 * mm, 35 * mm, 35 * mm], repeatRows=1)
    tableau.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), VIOLET), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, TEINTE]),
        ("LINEBELOW", (0, -1), (-1, -1), 0.5, VIOLET),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    el += [tableau, Spacer(1, 4 * mm)]

    total = Table([[Paragraph("Total payé", s["total"]), Paragraph(total_ligne, s["total_droite"])]], colWidths=[100 * mm, 70 * mm])
    total.setStyle(TableStyle([("ALIGN", (1, 0), (1, 0), "RIGHT"), ("BACKGROUND", (0, 0), (-1, -1), TEINTE),
                               ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    el += [total, Spacer(1, 6 * mm)]

    el.append(Paragraph(f"<b>Mode de paiement :</b> {_echapper(LIBELLES_MODES.get(mode, mode))}", s["normal"]))
    if reference:
        el.append(Paragraph(f"<b>Référence de la transaction :</b> {_echapper(reference)}", s["normal"]))
    el.append(Spacer(1, 10 * mm))
    el.append(Paragraph(_echapper(note), s["petit"]))
    el.append(Paragraph(
        "Ce reçu atteste du paiement indiqué. Il ne remplace pas une facture. "
        "Conservez-le comme preuve de paiement.", s["petit"]))
    doc.build(el)
    return tampon.getvalue()


def recu_commande_pdf(paiement):
    """PDF du reçu d'un paiement en ligne réussi. Lève ValueError si le paiement n'y donne pas droit."""
    if not eligible_commande(paiement):
        raise ValueError("Aucun reçu pour ce paiement (il doit être réussi et fait en ligne).")
    c = paiement.commande
    lignes = [[l.libelle, str(l.quantite), _montant(l.prix_unitaire, c.devise), _montant(l.montant, c.devise)]
              for l in c.lignes.all()]
    if c.frais_livraison:
        lignes.append(["Frais de livraison", "1", _montant(c.frais_livraison, c.devise), _montant(c.frais_livraison, c.devise)])
    return _construire(
        numero=numero_recu_commande(paiement), date=timezone.localtime(paiement.modifie_le),
        client_lignes=[c.nom_client, c.email, c.telephone], lignes=lignes,
        total_ligne=_montant(paiement.montant, paiement.devise), mode=paiement.mode,
        reference=paiement.reference_externe, note=f"Commande n° {c.numero}.",
    )


def recu_echeance_pdf(echeance):
    """PDF du reçu d'une échéance d'abonnement payée en ligne."""
    if not eligible_echeance(echeance):
        raise ValueError("Aucun reçu pour cette échéance (elle doit être payée en ligne).")
    a = echeance.abonnement
    client = a.client
    designation = f"Abonnement {a.formule.nom} ({a.get_type_display()}) : échéance {echeance.rang}"
    return _construire(
        numero=numero_recu_echeance(echeance), date=timezone.localtime(echeance.date_paiement or timezone.now()),
        client_lignes=[client.get_full_name() or client.username, client.email],
        lignes=[[designation, "1", _montant(echeance.montant, a.devise), _montant(echeance.montant, a.devise)]],
        total_ligne=_montant(echeance.montant, a.devise), mode=echeance.mode_paiement,
        reference=echeance.reference, note=f"Abonnement n° {a.numero}.",
    )


def envoyer_recu_commande(paiement):
    """Envoie le reçu par email au client (si on a son adresse). Ne lève jamais d'erreur : un échec d'envoi ne doit pas bloquer le paiement."""
    try:
        if not eligible_commande(paiement) or not paiement.commande.email:
            return False
        c = paiement.commande
        message = EmailMessage(
            subject=f"Votre reçu de paiement {numero_recu_commande(paiement)}",
            body=f"Bonjour {c.nom_client.split()[0] if c.nom_client.split() else ''},\n\nMerci pour votre paiement. "
                 f"Vous trouverez votre reçu en pièce jointe (commande {c.numero}).\n\nSAJOI Event",
            to=[c.email],
        )
        message.attach(f"{numero_recu_commande(paiement)}.pdf", recu_commande_pdf(paiement), "application/pdf")
        message.send()
        return True
    except Exception:  # noqa: BLE001
        return False


def envoyer_recu_echeance(echeance):
    try:
        if not eligible_echeance(echeance) or not echeance.abonnement.client.email:
            return False
        a = echeance.abonnement
        message = EmailMessage(
            subject=f"Votre reçu de paiement {numero_recu_echeance(echeance)}",
            body=f"Bonjour,\n\nMerci pour votre paiement. Votre reçu est en pièce jointe "
                 f"(abonnement {a.numero}, échéance {echeance.rang}).\n\nSAJOI Event",
            to=[a.client.email],
        )
        message.attach(f"{numero_recu_echeance(echeance)}.pdf", recu_echeance_pdf(echeance), "application/pdf")
        message.send()
        return True
    except Exception:  # noqa: BLE001
        return False
