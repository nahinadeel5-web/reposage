"""Streamlit Community Cloud entrypoint for the RepoSage FastAPI backend.

Temporary startup diagnostics are written to the app logs so we can identify
whether startup stops during imports, backend initialization, or app creation.
"""
print("[RepoSage startup] streamlit_api.py execution began", flush=True)

from contextlib import asynccontextmanager
import os
from pathlib import Path
import sys

print("[RepoSage startup] standard-library imports completed", flush=True)

import streamlit as st
from starlette.routing import Mount

print(f"[RepoSage startup] Streamlit {st.__version__} imported", flush=True)

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"

try:
    configured_secrets = st.secrets
    print("[RepoSage startup] Streamlit secrets loaded", flush=True)
except Exception as error:
    print(f"[RepoSage startup] secrets unavailable: {type(error).__name__}", flush=True)
    configured_secrets = {}

for key, value in configured_secrets.items():
    if not isinstance(value, (dict, list, tuple)):
        os.environ[str(key)] = str(value)

print("[RepoSage startup] scalar secrets bridged to environment", flush=True)

sys.path.insert(0, str(BACKEND_DIR))
print(f"[RepoSage startup] backend path added: {BACKEND_DIR}", flush=True)

print("[RepoSage startup] importing app.main begins", flush=True)
from app.main import app as reposage_api  # noqa: E402
print("[RepoSage startup] app.main imported successfully", flush=True)


@asynccontextmanager
async def combined_lifespan(_app):
    print("[RepoSage startup] combined lifespan begins", flush=True)
    async with reposage_api.router.lifespan_context(reposage_api):
        print("[RepoSage startup] FastAPI lifespan entered", flush=True)
        yield
    print("[RepoSage startup] FastAPI lifespan exited", flush=True)


print("[RepoSage startup] creating st.App", flush=True)
app = st.App(
    Path(__file__).with_name("streamlit_home.py"),
    lifespan=combined_lifespan,
    routes=[Mount("/api", app=reposage_api)],
)
print("[RepoSage startup] st.App created successfully", flush=True)
