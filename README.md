# SAJOI Event – Boutique en ligne

Site e-commerce événementiel (Pâtisserie, Décoration, Surprise) avec espace administrateur.
Stack : Python, Django, PostgreSQL, templates Django, Tailwind, HTMX.

## Démarrage (à faire une fois dans VS Code)
1. Créer l'environnement : `python -m venv .venv` puis l'activer
2. Installer : `pip install -r dependances/developpement.txt`
3. Copier `.env.example` en `.env` et remplir les valeurs
4. Créer le projet Django dans ce dossier : `django-admin startproject configuration .` (écraser les fichiers vides de `configuration/` si demandé, puis les scinder en `parametres/base.py`, `developpement.py`, `production.py`)
5. Créer la base PostgreSQL, puis `python manage.py migrate`
6. `python manage.py createsuperuser` puis `python manage.py runserver`
7. Front : `npm install` puis installer Tailwind

## Synchronisation avec GitHub
Après chaque commit, le hook Git pousse automatiquement la branche courante vers `origin`.
Pour activer ce comportement dans ce clone : `git config core.hooksPath .githooks`.
Seuls les changements inclus dans le commit sont envoyés. Les fichiers non commités restent locaux.

## Organisation
- `configuration/` : réglages (dev et prod séparés) et routes principales
- `applications/` : une application par domaine (voir `documentation/MODELE_DE_DONNEES.md`)
- `gabarits/` : pages, une par maquette (`documentation/DESIGN.md`)
- `statique/` et `medias/` : fichiers statiques et téléversements
- `traductions/` : traductions français et anglais
- `documentation/` : phases, modèle de données et feuille de route

## Phases
- Phase 1 (lancement) : noyau, comptes, tarifs, catalogue, personnalisation, commandes, paiements, notifications, tableau_de_bord
- Phase 2 (croissance) : abonnements, services, multi-pays complet, CIPS (après validation juridique)

## Démo en ligne (Render)

Le fichier `render.yaml` configure une démo Django sur Render avec PostgreSQL.
Pour la publier, ouvrez le [tableau de bord Render](https://dashboard.render.com/blueprints),
choisissez **New Blueprint Instance**, connectez ce dépôt GitHub puis cliquez sur
**Apply**. Render créera les services, générera la clé secrète Django et chargera
les données de départ (pays, catégories, produits d'exemple, moyens de paiement et
goûts de gâteau). Une fois le premier déploiement terminé, l'URL publique apparaît
dans le tableau de bord du service web. Les nouveaux commits sur `main` sont ensuite
déployés automatiquement.

Pour un service web créé manuellement, la commande de build doit aussi exécuter
les migrations et les commandes de données initiales définies dans `render.yaml`.
Le catalogue initial ne contient que Muffins et Biscuits, sans tarifs ni photos :
complétez ces informations dans l'administration Django avant une présentation
commerciale.

Cette configuration utilise les offres gratuites pour une démonstration seulement :
le service web s'endort après 15 minutes sans visite et peut prendre environ une
minute à redémarrer; la base PostgreSQL gratuite expire après 30 jours. Les fichiers
téléversés ne sont pas conservés après un redémarrage ou un redéploiement. Ne pas y
saisir de données réelles ni utiliser de vrais paiements.
