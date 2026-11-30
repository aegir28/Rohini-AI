"""ASGI entry point: `uvicorn rohini.api.main:app` (needs env, see README). Importing this module builds the app."""
from .app import create_app

app = create_app()
