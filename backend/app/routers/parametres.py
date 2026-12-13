"""Paramétrage des heures dues des enseignants permanents par grade."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    GRADES_ENSEIGNANT,
    charger_heures_dues_par_grade,
    enregistrer_heures_dues_par_grade,
)
from ..security import admin_ou_gestionnaire

router = APIRouter(prefix="/api/parametres", tags=["parametres"])


class HeuresDuesPayload(BaseModel):
    """Barème saisi : ``{"Professeur": 84, "Assistant": 168, ...}``."""

    valeurs: dict[str, int]

    @field_validator("valeurs")
    @classmethod
    def _grades_connus(cls, valeurs: dict[str, int]) -> dict[str, int]:
        inconnus = [grade for grade in valeurs if grade not in GRADES_ENSEIGNANT]
        if inconnus:
            raise ValueError(
                "Grade inconnu : "
                + ", ".join(sorted(inconnus))
                + ". Grades possibles : "
                + ", ".join(GRADES_ENSEIGNANT)
                + "."
            )
        for grade, heures in valeurs.items():
            if heures < 0:
                raise ValueError(
                    f"Les heures dues de « {grade} » ne peuvent pas être négatives."
                )
        return valeurs


def _reponse(valeurs: dict[str, int]) -> dict:
    return {
        "grades": list(GRADES_ENSEIGNANT),
        "heures_dues": valeurs,
    }


@router.get("/heures-dues")
def lire_heures_dues(
    db: Session = Depends(get_db),
    _=Depends(admin_ou_gestionnaire),
):
    """Barème courant des heures dues par grade."""
    return _reponse(charger_heures_dues_par_grade(db))


@router.put("/heures-dues")
def maj_heures_dues(
    payload: HeuresDuesPayload,
    db: Session = Depends(get_db),
    _=Depends(admin_ou_gestionnaire),
):
    """Enregistre le barème des heures dues des enseignants permanents."""
    try:
        valeurs = enregistrer_heures_dues_par_grade(db, payload.valeurs)
    except Exception as exc:  # pragma: no cover - sécurité supplémentaire
        db.rollback()
        raise HTTPException(400, f"Impossible d'enregistrer le barème : {exc}")
    return _reponse(valeurs)
