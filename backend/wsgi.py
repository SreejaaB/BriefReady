"""Production entry point, e.g.: gunicorn --bind 0.0.0.0:$PORT --workers 2 --timeout 75 wsgi:app"""

from app import create_app

app = create_app()
