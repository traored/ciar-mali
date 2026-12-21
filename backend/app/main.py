"""Point d'entrÃ©e de l'API FastAPI."""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from .config import CORS_ORIGINS
from .routers import (
    documents_admin,
    auth,
    crud,
    dashboard,
    edt_individuels,
    exports,
    generation,
    heures,
    imports,
    notes,
    notifications,
    parametres,
    seances,
    surveillances,
    surveillants,
)
from .seed import initialiser_base

RACINE = Path(__file__).resolve().parent.parent
BUILD_WEB = RACINE.parent / "frontend" / "build" / "web"


def _migrer_surveillance_heures():
    from sqlalchemy import text
    from .database import engine
    stmts = [
        "ALTER TABLE surveillances ADD COLUMN IF NOT EXISTS heure_debut VARCHAR(10) DEFAULT ''",
        "ALTER TABLE surveillances ADD COLUMN IF NOT EXISTS heure_fin VARCHAR(10) DEFAULT ''",
    ]
    try:
        with engine.begin() as conn:
            for stmt in stmts:
                try:
                    conn.execute(text(stmt))
                except Exception:
                    try:
                        conn.execute(text(stmt.replace(" ADD COLUMN IF NOT EXISTS ", " ADD COLUMN ")))
                    except Exception:
                        pass
    except Exception:
        pass


@asynccontextmanager
async def cycle_de_vie(_app: FastAPI):
    initialiser_base()
    _migrer_surveillance_heures()
    yield


app = FastAPI(
    title="Gestion des emplois du temps universitaires",
    description="API de gestion des enseignants, UE, groupes, salles, sÃ©ances et heures effectuÃ©es.",
    version="1.0.0",
    lifespan=cycle_de_vie,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(crud.router)
app.include_router(seances.router)
app.include_router(dashboard.router)
app.include_router(heures.router)
app.include_router(edt_individuels.router)
app.include_router(generation.router)
app.include_router(exports.router)
app.include_router(imports.router)
app.include_router(notes.router)
app.include_router(notifications.router)
app.include_router(parametres.router)
app.include_router(surveillances.router)
app.include_router(surveillants.router)
app.include_router(documents_admin.router)


@app.middleware("http")
async def interface_sans_cache(request, call_next):
    """Ã‰vite que le navigateur serve une ancienne version de l'interface Flutter."""
    response = await call_next(request)
    if request.url.path.startswith("/app"):
        response.headers["Cache-Control"] = "no-store, max-age=0"
    return response


@app.exception_handler(Exception)
async def erreur_interne(request: Request, exc: Exception):
    """Renvoie un message JSON explicite au lieu d'une page Â« 500 Â» brute.

    Les erreurs mÃ©tier (``HTTPException``) conservent leur traitement habituel :
    ce gestionnaire ne couvre que les exceptions inattendues.
    """
    logging.getLogger("ciar").exception(
        "Erreur non gÃ©rÃ©e sur %s %s", request.method, request.url.path
    )
    return JSONResponse(
        status_code=500,
        content={
            "detail": (
                "Une erreur interne est survenue : "
                f"{exc.__class__.__name__} â€” {exc}"
            )
        },
    )


@app.get("/api/sante", tags=["systÃ¨me"])
def sante():
    return {
        "statut": "ok",
        "application": "Gestion des emplois du temps universitaires",
        "version": "2026-12-21-surveillances-stats-aggregation1",
    }


if BUILD_WEB.exists():
    app.mount("/app", StaticFiles(directory=str(BUILD_WEB), html=True), name="interface")


@app.get("/", include_in_schema=False)
def accueil():
    if BUILD_WEB.exists():
        return RedirectResponse("/app/")
    return {
        "message": "API opÃ©rationnelle. Interface Flutter : lancez `flutter run -d chrome` dans frontend/.",
        "documentation": "/docs",
        "sante": "/api/sante",
    }

