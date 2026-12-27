"""Vercel ASGI entry point: expose only the isolated synthetic application."""
from backend.api.public_demo import create_public_app

app = create_public_app()
