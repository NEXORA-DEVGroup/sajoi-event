# Point d'entrée Django
#!/usr/bin/env python
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "configuration.parametres.developpement")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Django n'est pas installé. Activez l'environnement virtuel (.venv) "
            "et lancez : pip install -r dependances/developpement.txt"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()