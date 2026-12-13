"""API des emplois du temps individuels (administration et gestionnaires)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..edt_individuels import (
    identifiant_enseignant_connecte,
    normaliser_periode,
    rapport_edt_individuels,
)
from ..models import Utilisateur
from ..security import admin_ou_gestionnaire, enseignant_seul

router = APIRouter(
    prefix="/api/edt-individuels",
    tags=["emplois du temps individuels"],
)


@router.get("")
def liste_edt_individuels(
    annee: str | None = Query(None, description="Année universitaire, ex. 2026-2027"),
    periode: str = Query(
        "impairs",
        description="« impairs », « pairs » ou numéro de semestre de 1 à 10",
    ),
    semestre_numero: int | None = Query(None, ge=1, le=10),
    type_emploi: str = Query(
        "effectuees",
        alias="type",
        description="« effectuees » ou « planifiees » (séances × 2 h)",
    ),
    enseignant_id: int | None = Query(None),
    db: Session = Depends(get_db),
    _utilisateur=Depends(admin_ou_gestionnaire),
):
    """Grille de tous les enseignants, ou d'un seul si ``enseignant_id`` est fourni."""
    try:
        return rapport_edt_individuels(
            db,
            annee=annee,
            periode=normaliser_periode(periode, semestre_numero),
            enseignant_id=enseignant_id,
            type_emploi=type_emploi,
        )
    except ValueError as exc:
        code = 404 if "introuvable" in str(exc).lower() else 422
        raise HTTPException(code, str(exc))


@router.get("/moi")
def mon_edt_individuel(
    annee: str | None = Query(None, description="Année universitaire, ex. 2026-2027"),
    periode: str = Query("impairs"),
    semestre_numero: int | None = Query(None, ge=1, le=10),
    type_emploi: str = Query("effectuees", alias="type"),
    utilisateur: Utilisateur = Depends(enseignant_seul),
    db: Session = Depends(get_db),
):
    """Espace enseignant : uniquement l'emploi du temps du compte connecté."""
    try:
        identifiant = identifiant_enseignant_connecte(utilisateur)
        return rapport_edt_individuels(
            db,
            annee=annee,
            periode=normaliser_periode(periode, semestre_numero),
            enseignant_id=identifiant,
            type_emploi=type_emploi,
        )
    except ValueError as exc:
        code = 404 if "introuvable" in str(exc).lower() or "profil" in str(exc).lower() else 422
        raise HTTPException(code, str(exc))
