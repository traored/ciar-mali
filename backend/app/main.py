"""Point d'entrée de l'API FastAPI."""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from .config import CORS_ORIGINS
from .routers import (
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


@asynccontextmanager
async def cycle_de_vie(_app: FastAPI):
    initialiser_base()
    yield


app = FastAPI(
    title="Gestion des emplois du temps universitaires",
    description="API de gestion des enseignants, UE, groupes, salles, séances et heures effectuées.",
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


@app.middleware("http")
async def interface_sans_cache(request, call_next):
    """Évite que le navigateur serve une ancienne version de l'interface Flutter."""
    response = await call_next(request)
    if request.url.path.startswith("/app"):
        response.headers["Cache-Control"] = "no-store, max-age=0"
    return response


@app.exception_handler(Exception)
async def erreur_interne(request: Request, exc: Exception):
    """Renvoie un message JSON explicite au lieu d'une page « 500 » brute.

    Les erreurs métier (``HTTPException``) conservent leur traitement habituel :
    ce gestionnaire ne couvre que les exceptions inattendues.
    """
    logging.getLogger("ciar").exception(
        "Erreur non gérée sur %s %s", request.method, request.url.path
    )
    return JSONResponse(
        status_code=500,
        content={
            "detail": (
                "Une erreur interne est survenue : "
                f"{exc.__class__.__name__} — {exc}"
            )
        },
    )


@app.get("/api/sante", tags=["système"])
def sante():
    return {"statut": "ok", "application": "Gestion des emplois du temps universitaires"}


if BUILD_WEB.exists():
    app.mount("/app", StaticFiles(directory=str(BUILD_WEB), html=True), name="interface")


@app.get("/", include_in_schema=False)
def accueil():
    if BUILD_WEB.exists():
        return RedirectResponse("/app/")
    return {
        "message": "API opérationnelle. Interface Flutter : lancez `flutter run -d chrome` dans frontend/.",
        "documentation": "/docs",
        "sante": "/api/sante",
    }
