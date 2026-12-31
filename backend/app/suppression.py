"""Suppression massive des séances planifiées à partir d'une semaine donnée.

Le bouton « Supprimer » est l'inverse de « Completer » : il agit sur les
semaines cochées (semaine sélectionnée incluse), dans le périmètre des filtres
en cours (Affichage / cible, Niveau, Semaine, parité) et des semestres affichés.
Les séances ``annulee``, ``effectuee`` ou ``verrouillee`` sont conservées ;
seules les séances planifiées et non verrouillées sont supprimées.
"""
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .complement import (
    MODES,
    _correspondance_filtree,
    _options_seances,
    _semestres_affiches,
)
from .models import Seance
from .scheduler import _semaines_par_lundi, lundi_semaine


def supprimer_seances(db: Session, payload) -> dict:
    """Supprime les séances modifiables des semaines cochées."""
    mode = (payload.mode or "niveau").strip().lower()
    if mode not in MODES:
        raise HTTPException(400, "Mode d'affichage invalide")
    if mode != "global" and payload.cible_id is None:
        raise HTTPException(400, "Sélectionnez une cible pour supprimer des séances")

    reference, semestres = _semestres_affiches(db, payload)
    semaines_demandees = sorted(
        {int(numero) for numero in (payload.semaines or []) if int(numero) >= payload.semaine}
    )
    if not semaines_demandees:
        return {
            "supprimees": 0,
            "semaines": [],
            "conservees_effectuees": 0,
            "conservees_verrouillees": 0,
            "conservees_annulees": 0,
            "message": "Aucune semaine sélectionnée pour la suppression.",
        }

    lundi_source = lundi_semaine(reference, payload.semaine)
    lundi_max = max(lundi_semaine(semestre, semestre.semaines or 1) for semestre in semestres)

    # Numéros de semaine de chaque semestre affiché pour les semaines civiles
    # dont le numéro dans le semestre de référence a été coché.
    cibles: dict[tuple[int, int], int] = {}
    lundi = lundi_source
    while lundi <= lundi_max:
        numero_reference = _semaines_par_lundi(
            db, lundi, semestres=[reference]
        ).get(reference.id)
        if numero_reference is not None and numero_reference in semaines_demandees:
            for semestre_id, numero in _semaines_par_lundi(
                db, lundi, semestres=semestres
            ).items():
                cibles[(semestre_id, numero)] = numero_reference
        lundi += timedelta(weeks=1)

    a_supprimer: list[Seance] = []
    semaines_supprimees: set[int] = set()
    conservees_effectuees = 0
    conservees_verrouillees = 0
    conservees_annulees = 0

    for seance in (
        db.query(Seance)
        .options(*_options_seances())
        .order_by(Seance.id)
        .all()
    ):
        numero_reference = cibles.get((seance.semestre_id, seance.semaine))
        if numero_reference is None:
            continue
        if not _correspondance_filtree(seance, mode, payload.cible_id):
            continue
        if seance.statut == "annulee":
            conservees_annulees += 1
            continue
        if seance.statut == "effectuee":
            conservees_effectuees += 1
            continue
        if seance.verrouillee:
            conservees_verrouillees += 1
            continue
        a_supprimer.append(seance)
        semaines_supprimees.add(numero_reference)

    for seance in a_supprimer:
        db.delete(seance)
    if a_supprimer:
        db.commit()
    else:
        db.rollback()

    parties = []
    if a_supprimer:
        parties.append(f"{len(a_supprimer)} séance(s) supprimée(s).")
        parties.append(
            "Semaines : " + ", ".join(str(n) for n in sorted(semaines_supprimees)) + "."
        )
    else:
        parties.append("Aucune séance supprimée sur les semaines sélectionnées.")
    if conservees_effectuees:
        parties.append(f"{conservees_effectuees} séance(s) effectuée(s) conservée(s).")
    if conservees_verrouillees:
        parties.append(f"{conservees_verrouillees} séance(s) verrouillée(s) conservée(s).")
    if conservees_annulees:
        parties.append(f"{conservees_annulees} séance(s) annulée(s) conservée(s).")

    return {
        "supprimees": len(a_supprimer),
        "semaines": sorted(semaines_supprimees),
        "conservees_effectuees": conservees_effectuees,
        "conservees_verrouillees": conservees_verrouillees,
        "conservees_annulees": conservees_annulees,
        "message": " ".join(parties),
    }
