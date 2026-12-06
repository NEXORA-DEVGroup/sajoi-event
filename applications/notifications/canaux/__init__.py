# notifications : canaux/__init__.py
from .email import envoyer_email
from .whatsapp import envoyer_whatsapp

CANAUX = {
    "email": envoyer_email,
    "whatsapp": envoyer_whatsapp,
}