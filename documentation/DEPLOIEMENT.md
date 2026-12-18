# Mise en ligne de SAJOI Event

Guide pour un serveur Linux (Ubuntu) situé au Canada, comme prévu au devis. Remplacez `exemple.com` par le vrai nom de domaine.

## Avant de commencer : trois choix à faire avec le client
1. **Le serveur** : un petit serveur privé virtuel (VPS) au Canada, avec Ubuntu LTS. Le devis prévoit environ 5 000 à 15 000 FCFA par mois. Comparez plusieurs hébergeurs avant de souscrire.
2. **Le nom de domaine** (par exemple sajoievent.com) : environ 8 000 à 20 000 FCFA par an selon le devis. Le client doit en être propriétaire.
3. **L'envoi des emails** : un compte SMTP (messagerie professionnelle ou service d'envoi d'emails). Pas de service choisi pour l'instant.

## 1. Préparer le serveur
```
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3-venv postgresql nginx certbot python3-certbot-nginx ufw git
sudo ufw allow OpenSSH && sudo ufw allow 'Nginx Full' && sudo ufw enable
```

## 2. Créer la base de données
```
sudo -u postgres psql -c "CREATE USER sajoi WITH PASSWORD 'CHOISIR-UN-MOT-DE-PASSE-SOLIDE';"
sudo -u postgres psql -c "CREATE DATABASE sajoi OWNER sajoi;"
```

## 3. Installer le projet
```
sudo adduser --system --group --home /srv/sajoi sajoi
sudo mkdir -p /srv/sajoi && sudo chown sajoi:sajoi /srv/sajoi
```
Copiez ensuite le dossier du projet dans `/srv/sajoi` (avec git ou avec `scp`), sans le dossier `.venv` ni `db.sqlite3`. Puis :
```
cd /srv/sajoi
sudo -u sajoi python3 -m venv .venv
sudo -u sajoi .venv/bin/pip install -r dependances/production.txt
sudo -u sajoi mkdir -p medias
sudo chmod 755 /srv/sajoi /srv/sajoi/medias
```

## 4. Le fichier `/srv/sajoi/.env`
Créez-le (`sudo -u sajoi nano /srv/sajoi/.env`) :
```
SECRET_KEY=une-longue-suite-de-caracteres-aleatoires
DEBUG=False
ALLOWED_HOSTS=exemple.com,www.exemple.com
DATABASE_URL=postgres://sajoi:LE-MOT-DE-PASSE@localhost:5432/sajoi
FORCER_HTTPS=True
HSTS_SECONDS=3600
EMAIL_HOST=smtp.exemple.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=adresse@exemple.com
EMAIL_HOST_PASSWORD=le-mot-de-passe-de-la-messagerie
DEFAULT_FROM_EMAIL=SAJOI Event <adresse@exemple.com>
URL_DU_SITE=https://exemple.com
```
`URL_DU_SITE` est l'adresse publique du site, sans `/` à la fin : elle sert aux liens des emails (par exemple « confirmez la réception de votre commande »). Sans elle, ces liens pointent vers `127.0.0.1` et ne marchent pas pour le client.
Pour générer une clé secrète : `python3 -c "import secrets; print(secrets.token_urlsafe(60))"`. Ne partagez jamais ce fichier et ne le mettez pas dans git.

## 5. Initialiser le site
`manage.py` utilise les réglages de développement par défaut : indiquez ceux de production.
```
cd /srv/sajoi
export DJANGO_SETTINGS_MODULE=configuration.parametres.production
sudo -E -u sajoi .venv/bin/python manage.py migrate
sudo -E -u sajoi .venv/bin/python manage.py collectstatic --noinput
sudo -E -u sajoi .venv/bin/python manage.py createsuperuser
sudo -E -u sajoi .venv/bin/python manage.py charger_donnees_initiales
sudo -E -u sajoi .venv/bin/python manage.py charger_livraison
sudo -E -u sajoi .venv/bin/python manage.py charger_categories
sudo -E -u sajoi .venv/bin/python manage.py charger_gouts_gateaux
sudo -E -u sajoi .venv/bin/python manage.py charger_moyens_paiement
sudo -E -u sajoi .venv/bin/python manage.py charger_messages
```

## 6. Lancer le site en permanence
Créez `/etc/systemd/system/sajoi.service` :
```
[Unit]
Description=SAJOI Event
After=network.target postgresql.service

[Service]
User=sajoi
Group=sajoi
WorkingDirectory=/srv/sajoi
Environment=DJANGO_SETTINGS_MODULE=configuration.parametres.production
ExecStart=/srv/sajoi/.venv/bin/gunicorn configuration.wsgi:application --bind 127.0.0.1:8000 --workers 3
Restart=always

[Install]
WantedBy=multi-user.target
```
Puis :
```
sudo systemctl daemon-reload
sudo systemctl enable --now sajoi
sudo systemctl status sajoi
```
Pour lire les erreurs : `sudo journalctl -u sajoi -n 50`.

## 7. Le serveur web (nginx)
Créez `/etc/nginx/sites-available/sajoi` :
```
server {
    listen 80;
    server_name exemple.com www.exemple.com;
    client_max_body_size 30M;

    location /media/ {
        alias /srv/sajoi/medias/;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```
```
sudo ln -s /etc/nginx/sites-available/sajoi /etc/nginx/sites-enabled/sajoi
sudo nginx -t && sudo systemctl reload nginx
```

## 8. Le certificat HTTPS
Le nom de domaine doit déjà pointer vers l'adresse du serveur (enregistrement DNS de type A).
```
sudo certbot --nginx -d exemple.com -d www.exemple.com
```
Une fois le HTTPS vérifié pendant quelques jours, passez `HSTS_SECONDS=31536000` dans `.env`, puis `sudo systemctl restart sajoi`.

## 9. Les sauvegardes
Créez `/usr/local/bin/sauvegarde-sajoi.sh` (puis `sudo chmod +x`) :
```
#!/bin/bash
set -e
DOSSIER=/srv/sauvegardes
mkdir -p "$DOSSIER"
DATE=$(date +%F)
sudo -u postgres pg_dump sajoi | gzip > "$DOSSIER/base-$DATE.sql.gz"
tar czf "$DOSSIER/medias-$DATE.tar.gz" -C /srv/sajoi medias
find "$DOSSIER" -type f -mtime +14 -delete
```
Chaque nuit à 2 h (`sudo crontab -e`) :
```
0 2 * * * /usr/local/bin/sauvegarde-sajoi.sh
```
**Copiez régulièrement ces sauvegardes hors du serveur** (autre machine ou stockage distant), sinon elles disparaissent avec lui. Testez au moins une fois une restauration.

## 10. Mettre à jour le site plus tard
```
cd /srv/sajoi
# copier ou récupérer les nouveaux fichiers, puis :
export DJANGO_SETTINGS_MODULE=configuration.parametres.production
sudo -E -u sajoi .venv/bin/pip install -r dependances/production.txt
sudo -E -u sajoi .venv/bin/python manage.py migrate
sudo -E -u sajoi .venv/bin/python manage.py collectstatic --noinput
sudo systemctl restart sajoi
```

## 10 bis. Les tâches quotidiennes
Deux commandes doivent tourner **chaque jour** (`sudo crontab -e`). Sans elles, les abonnements en retard ne passent pas en retard, les rappels ne partent pas et la remise à zéro du CIPS n'est jamais appliquée (tant que le programme partenaire est fermé, elle ne fait rien).
```
10 6 * * * cd /srv/sajoi && DJANGO_SETTINGS_MODULE=configuration.parametres.production sudo -E -u sajoi .venv/bin/python manage.py marquer_retards
20 6 * * * cd /srv/sajoi && DJANGO_SETTINGS_MODULE=configuration.parametres.production sudo -E -u sajoi .venv/bin/python manage.py envoyer_rappels
```
Vérifiez à la main une première fois que chaque commande se termine sans erreur.

## Avant d'ouvrir au public
- [ ] Le certificat HTTPS fonctionne et `http://` redirige vers `https://`.
- [ ] Un email de test arrive bien : `sudo -E -u sajoi .venv/bin/python manage.py shell -c "from django.core.mail import send_mail; send_mail('Test', 'Bonjour', None, ['votre@email.com'])"`
- [ ] L'adresse de contact, les téléphones et le slogan sont corrects dans « Paramètres du site ».
- [ ] Les **prix** sont saisis pour chaque zone (Afrique et autres continents) : parts, étages, produits.
- [ ] Les **quartiers** de Ouagadougou et de Bobo-Dioulasso sont saisis avec leur palier. Une ville sans quartier n'a pas de frais de livraison.
- [ ] Trois-Rivières reste **désactivée** tant que ses frais de livraison ne sont pas saisis.
- [ ] Seul le paiement à la livraison est actif tant que carte et Mobile Money ne sont pas branchés.
- [ ] Une commande de test complète a été passée, suivie jusqu'à « livrée », puis supprimée ou annulée.
- [ ] Les comptes de l'équipe (propriétaire, pâtissier, livreur) sont créés avec des mots de passe solides, et le compte super-utilisateur n'est utilisé que par vous.
- [ ] Une sauvegarde a été faite et restaurée avec succès au moins une fois.
- [ ] Les deux tâches quotidiennes (section 10 bis) sont installées.
- [ ] Le formulaire de contact envoie bien un email à l'adresse de contact (test depuis la page Contact).
