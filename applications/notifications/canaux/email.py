# notifications : canaux/email.py
from django.core.mail import send_mail


def envoyer_email(destinataire, sujet, corps):
    send_mail(sujet, corps, None, [destinataire], fail_silently=False)