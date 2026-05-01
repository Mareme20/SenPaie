# SenPaie

SenPaie est une application Django de gestion de la paie et des ressources humaines. Elle prend en charge la gestion des employés, des congés, des absences, des heures supplémentaires, les rapports de paie et les exports PDF/CSV.

## Fonctionnalités principales

- Gestion des employés
- Gestion des départements
- Gestion des demandes de congés
- Suivi des soldes de congés
- Génération de rapports (payroll, annuels, répertoire)
- Interface d’administration via Django

## Prérequis

- Python 3.11+ recommandé
- Virtualenv ou environnement Python isolé
- pip

## Installation

1. Clone le dépôt ou place-toi dans le dossier du projet.
2. Crée et active un environnement virtuel :

```bash
python3 -m venv venv
source venv/bin/activate
```

3. Installe les dépendances :

```bash
pip install -r requirements.txt
```

4. Applique les migrations :

```bash
python manage.py migrate
```

5. Crée un superutilisateur si nécessaire :

```bash
python manage.py createsuperuser
```

6. Démarre le serveur de développement :

```bash
python manage.py runserver
```

Le site sera accessible sur `http://127.0.0.1:8000/`.

## Structure du projet

- `core/` : configuration Django (`settings.py`, `urls.py`, `wsgi.py`, `asgi.py`)
- `employees/` : application principale
  - `models.py` : définitions des modèles métiers
  - `views.py` : vues et logique de rendu
  - `templates/` : templates HTML
  - `forms.py` : formulaires Django
  - `serializers.py` : API DRF
  - `tasks.py` : tâches asynchrones / futures améliorations
- `companies/` : application de gestion des entreprises et départements
- `templates/` : templates globaux du projet
- `static/` : fichiers CSS, JS et images
- `db.sqlite3` : base de données SQLite locale (générée après migration)

## Commandes utiles

- `python manage.py runserver` : lance le serveur local
- `python manage.py migrate` : applique les migrations
- `python manage.py makemigrations` : génère de nouvelles migrations
- `python manage.py createsuperuser` : créer un compte administrateur
- `python manage.py shell` : ouvre une console Python Django

## Notes

- Le fichier `requirements.txt` liste les dépendances actuelles :
  - `Django==6.0.3`
  - `djangorestframework==3.16.1`
  - `django-cors-headers==4.9.0`
  - `psycopg2-binary==2.9.11`
  - `asgiref==3.11.1`
  - `sqlparse==0.5.5`

- Le projet utilise `sqlite3` par défaut pour le développement. Pour la production, adapte la configuration de `core/settings.py` vers PostgreSQL ou une autre base de données.

## Améliorations possibles

- Ajout de notifications email
- Meilleure validation du flux de congés
- Rapports PDF/Excel avancés
- Authentification et autorisations plus fines
- Passage à PostgreSQL pour la production
