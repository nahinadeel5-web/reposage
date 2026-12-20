"""Streamlit Community Cloud entrypoint for the RepoSage FastAPI backend.

The Streamlit app owns the public root URL. The existing FastAPI application
is mounted under /api so the Next.js frontend can call it independently.
"""
from contextlib import asynccontextmanager
import os
from pathlib import Path
import sys

import streamlit as st
from starlette.routing import Mount


ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"

# Streamlit Community Cloud stores configured values in st.secrets.
# RepoSage's existing configuration reads environment variables, so bridge
# scalar secrets before importing the backend package.
try:
    configured_secrets = st.secrets
except Exception:
    configured_secrets = {}

for key, value in configured_secrets.items():
    if not isinstance(value, (dict, list, tuple)):
        os.environ[str(key)] = str(value)

sys.path.insert(0, str(BACKEND_DIR))

from app.main import app as reposage_api  # noqa: E402


@asynccontextmanager
async def combined_lifespan(_app):
    # Starlette Mount does not automatically run a mounted FastAPI app's
    # lifespan. This starts RepoSage's cleanup worker and closes its DB pool.
    async with reposage_api.router.lifespan_context(reposage_api):
        yield


app = st.App(
    Path(__file__).with_name("streamlit_home.py"),
    lifespan=combined_lifespan,
    routes=[Mount("/api", app=reposage_api)],
)
