from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

ROLES_EQUIPE = {"proprietaire", "patissier", "livreur"}

# Les étapes que chaque rôle a le droit de déclencher
ETAPES_PAR_ROLE = {
    "proprietaire": {"en_preparation", "en_livraison", "livree", "annulee"},
    "patissier": {"en_preparation", "en_livraison"},
    "livreur": {"livree"},
}
TOUTES_LES_ETAPES = {"en_preparation", "en_livraison", "livree", "annulee"}


def est_equipe(user):
    return user.is_authenticated and (user.is_superuser or user.role in ROLES_EQUIPE)


def equipe_requise(vue):
    """Réserve une page à l'équipe SAJOI (propriétaire, pâtissier, livreur)."""

    @login_required
    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        if not est_equipe(request.user):
            raise PermissionDenied
        return vue(request, *args, **kwargs)

    return enveloppe


def peut_passer_a(user, nouveau):
    if user.is_superuser:
        return nouveau in TOUTES_LES_ETAPES
    return nouveau in ETAPES_PAR_ROLE.get(user.role, set())


def peut_livrer(user, commande):
    """Un livreur ne confirme que ses propres livraisons ; le propriétaire peut confirmer n'importe laquelle."""
    if not peut_passer_a(user, "livree"):
        return False
    if user.is_superuser or user.role != "livreur":
        return True
    return commande.livreur_id == user.id


# --- Droits par domaine ---
ROLES_ABONNEMENTS = {"proprietaire"}  # paiements et abonnés : le propriétaire seulement
ROLES_DECORATIONS = {"proprietaire", "patissier"}


def a_un_role(user, roles):
    return user.is_authenticated and (user.is_superuser or user.role in roles)


def peut_gerer_abonnements(user):
    return a_un_role(user, ROLES_ABONNEMENTS)


def peut_gerer_decorations(user):
    return a_un_role(user, ROLES_DECORATIONS)


def droit_requis(verification):
    """Réserve une page aux personnes pour qui `verification(user)` est vrai."""

    def decorateur(vue):
        @login_required
        @wraps(vue)
        def enveloppe(request, *args, **kwargs):
            if not verification(request.user):
                raise PermissionDenied
            return vue(request, *args, **kwargs)

        return enveloppe

    return decorateur