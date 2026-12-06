# notifications : canaux/whatsapp.py
class CanalNonConfigure(Exception):
    """Le canal n'est pas encore branché."""


def envoyer_whatsapp(destinataire, sujet, corps):
    # À brancher plus tard (API WhatsApp Business).
    raise CanalNonConfigure("WhatsApp n'est pas encore branché.")