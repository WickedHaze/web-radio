"""WSGI entrypoint for gunicorn/waitress deployments."""
from app import create_app

application = create_app()
app = application
