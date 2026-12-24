"""WSGI entry point and shortcut for local development."""

import os

from app import app

if __name__ == "__main__":
    app.run(port=int(os.getenv("PORT", "5000")))
