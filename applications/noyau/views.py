# Vues de noyau
import time

from django.conf import settings
from django.core.mail import EmailMessage
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from applications.catalogue.models import Categorie, Produit
from applications.catalogue.selecteurs import prix_produit, produits_disponibles

from .contexte import pays_courant, zone_courante
from .forms import FormulaireContact
from .models import DiapositiveAccueil, ParametresSite, Pays


def accueil(request):
    zone = zone_courante(request)
    cartes = [(p, prix_produit(p, zone) if zone else None) for p in produits_disponibles()[:8]]
    diapositives = DiapositiveAccueil.objects.filter(active=True)
    return render(request, "accueil.html", {"cartes": cartes, "diapositives": diapositives})


@require_POST
def choisir_pays(request):
    code = request.POST.get("pays")
    if Pays.objects.filter(code_iso=code, actif=True).exists():
        request.session["pays_code"] = code
    suite = request.POST.get("next", "/")
    if not url_has_allowed_host_and_scheme(suite, allowed_hosts={request.get_host()}):
        suite = "/"
    return redirect(suite)


# Pages légales : les textes sont dans gabarits/pages/, les informations viennent des paramètres du site.
def mentions_legales(request):
    return render(request, "pages/mentions_legales.html")


def conditions_de_vente(request):
    return render(request, "pages/conditions_de_vente.html")


def confidentialite(request):
    return render(request, "pages/confidentialite.html")


def contact(request):
    envoye = request.GET.get("envoye") == "1"
    if request.method == "POST":
        formulaire = FormulaireContact(request.POST)
        if formulaire.is_valid():
            donnees = formulaire.cleaned_data
            # Robot ou envoi trop rapproché : on fait comme si c'était parti, sans rien envoyer.
            maintenant = time.time()
            if donnees["site_web"] or maintenant - request.session.get("dernier_contact", 0) < 60:
                return redirect(reverse("noyau:contact") + "?envoye=1")
            destinataire = ParametresSite.charger().email_contact or settings.DEFAULT_FROM_EMAIL
            corps = f"De : {donnees['nom']} <{donnees['email']}>\n\n{donnees['message']}"
            try:
                EmailMessage(
                    subject=f"[Contact site] {donnees['sujet']}",
                    body=corps,
                    to=[destinataire],
                    reply_to=[donnees["email"]],
                ).send()
            except Exception:  # noqa: BLE001
                formulaire.add_error(None, "Le message n'a pas pu être envoyé. Réessayez plus tard ou appelez-nous.")
            else:
                request.session["dernier_contact"] = maintenant
                return redirect(reverse("noyau:contact") + "?envoye=1")
    else:
        initial = {}
        # Bouton « Commander ce modèle » d'un produit sans prix : le message est déjà prêt.
        produit = Produit.objects.filter(slug=request.GET.get("produit", ""), actif=True).first()
        if produit:
            pays = pays_courant(request)
            initial = {
                "sujet": f"Commande : {produit.nom}",
                "message": f"Bonjour, je souhaite commander le modèle « {produit.nom} »"
                           + (f" (livraison : {pays.nom})" if pays else "")
                           + ". Pouvez-vous me confirmer le prix et la disponibilité ?",
            }
        formulaire = FormulaireContact(initial=initial)
    return render(request, "pages/contact.html", {"formulaire": formulaire, "envoye": envoye})


# Pages d'erreur
def page_introuvable(request, exception=None):
    return render(request, "erreurs/404.html", status=404)


def erreur_serveur(request):
    # Page autonome : elle ne touche ni à la base de données ni au menu, car l'erreur peut venir de là.
    return HttpResponse(render_to_string("erreurs/500.html"), status=500)


# Référencement
@require_GET
def robots(request):
    lignes = [
        "User-agent: *",
        "Disallow: /admin/",
        "Disallow: /gestion/",
        "Disallow: /comptes/",
        "Disallow: /panier/",
        "Disallow: /commande/",
        "Disallow: /suivi/",
        "",
        f"Sitemap: {request.build_absolute_uri(reverse('noyau:sitemap'))}",
        "",
    ]
    return HttpResponse("\n".join(lignes), content_type="text/plain; charset=utf-8")


@require_GET
def sitemap(request):
    chemins = [
        reverse("noyau:accueil"),
        reverse("abonnements:formules"),
        reverse("personnalisation:gateau"),
        reverse("personnalisation:decoration"),
        reverse("noyau:contact"),
        reverse("noyau:mentions_legales"),
        reverse("noyau:conditions_de_vente"),
        reverse("noyau:confidentialite"),
    ]
    chemins += [reverse("catalogue:categorie", args=[c.slug]) for c in Categorie.objects.filter(active=True)]
    chemins += [
        reverse("catalogue:produit", args=[p.slug])
        for p in Produit.objects.filter(actif=True, categorie__active=True)
    ]
    urls = "".join(f"<url><loc>{request.build_absolute_uri(c)}</loc></url>" for c in chemins)
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'
    )
    return HttpResponse(xml, content_type="application/xml")
