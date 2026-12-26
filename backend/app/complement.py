"""Répétition automatique des séances d'une semaine vers les semaines suivantes.

Le bouton « Completer » prend comme modèle les séances affichées pour la
semaine et les filtres en cours (Affichage / cible, Niveau, Semaine, parité),
puis les recopie dans les semaines civiles postérieures jusqu'à la fin des
semestres affichés, à l'exception des semaines exclues par l'utilisateur.
Deux garde-fous s'appliquent à chaque séance créée :

* aucun conflit de salle, d'enseignant ou de groupe (contrôle sur la semaine
  civile, tous semestres confondus, comme le générateur d'emploi du temps) ;
* le volume horaire total affecté à chaque enseignant n'est pas dépassé : les
  heures déjà comptabilisées (effectuées + planifiées, hors devoir/examen)
  plus les heures créées restent inférieures ou égales au volume déclaré par
  les affectations (heures effectuées + heures restantes).
"""
from collections import defaultdict
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session, joinedload, selectinload

from .models import Affectation, Seance, Semestre
from .scheduler import _occupations, _semaines_par_lundi, lundi_semaine
from .seances_utils import est_seance_evaluation, filtrer_seances_comptables
from .volumes import volumes_declares

MODES = frozenset({"global", "groupe", "enseignant", "salle", "niveau"})
_EPS = 1e-6


def _semestres_affiches(db: Session, payload) -> tuple[Semestre, list[Semestre]]:
    reference = db.get(Semestre, payload.semestre_id)
    if not reference:
        raise HTTPException(404, "Semestre introuvable")
    if payload.semaine > (reference.semaines or 0):
        raise HTTPException(
            400,
            f"La semaine doit être comprise entre 1 et {reference.semaines}.",
        )
    ids = list(dict.fromkeys(payload.semestre_ids or [reference.id]))
    semestres = [db.get(Semestre, identifiant) for identifiant in ids]
    semestres = [s for s in semestres if s is not None]
    if reference not in semestres:
        semestres.insert(0, reference)
    return reference, semestres


def _options_seances():
    return (
        selectinload(Seance.groupes),
        joinedload(Seance.ecue),
        joinedload(Seance.enseignant),
        joinedload(Seance.creneau),
    )


def _correspondance_filtree(seance: Seance, mode: str, cible_id: int | None) -> bool:
    """Filtre une séance comme la grille affichée par l'interface."""
    if mode == "groupe":
        return cible_id in seance.groupe_ids
    if mode == "enseignant":
        return seance.enseignant_id == cible_id
    if mode == "salle":
        return seance.salle_id == cible_id
    if mode == "niveau":
        return cible_id in seance.niveau_ids
    return True


def _signature(seance: Seance, semaine: int) -> tuple:
    return (
        seance.semestre_id,
        semaine,
        seance.creneau_id,
        seance.enseignant_id,
        seance.ecue_id,
        seance.salle_id,
        tuple(sorted(seance.groupe_ids)),
    )


def _seances_source(
    db: Session,
    semestres: list[Semestre],
    lundi_source,
    mode: str,
    cible_id: int | None,
) -> list[Seance]:
    """Séances de la semaine affichée, dédupliquées et hors évaluations."""
    correspondances = _semaines_par_lundi(db, lundi_source, semestres=semestres)
    if not correspondances:
        return []
    paires = set(correspondances.items())
    requete = (
        db.query(Seance)
        .options(*_options_seances())
        .filter(Seance.statut != "annulee")
        .order_by(Seance.semestre_id, Seance.creneau_id, Seance.id)
        .all()
    )
    sources: list[Seance] = []
    vues: set[tuple] = set()
    for seance in requete:
        if (seance.semestre_id, seance.semaine) not in paires:
            continue
        if est_seance_evaluation(seance.type_seance):
            continue
        if not _correspondance_filtree(seance, mode, cible_id):
            continue
        cle = _signature(seance, seance.semaine)
        if cle in vues:
            continue
        vues.add(cle)
        sources.append(seance)
    return sources


def _budgets_enseignants(db: Session, semestres: list[Semestre]) -> tuple[dict, dict, dict]:
    """Volume restant par (enseignant, ECUE) et par enseignant.

    Le volume de référence est celui déclaré par les affectations (somme
    CM/TD/TP avec mutualisation des CM communs, comme dans ``/api/heures``).
    On en retranche toutes les séances déjà comptabilisées (effectuées ou
    planifiées, hors DEVOIR/EXAMEN et annulées) du périmètre affiché :
    ``heures effectuées + heures restantes = volume total affecté``.
    """
    ids = [s.id for s in semestres]
    affectations = (
        db.query(Affectation)
        .options(joinedload(Affectation.ecue), joinedload(Affectation.groupe))
        .filter(Affectation.semestre_id.in_(ids))
        .all()
    )
    seances = filtrer_seances_comptables(
        db.query(Seance)
        .options(*_options_seances())
        .filter(Seance.semestre_id.in_(ids), Seance.statut != "annulee")
        .all()
    )

    par_ecue: dict[tuple[int, int], list[Affectation]] = defaultdict(list)
    for affectation in affectations:
        par_ecue[(affectation.enseignant_id, affectation.ecue_id)].append(affectation)

    declare_par_ecue: dict[tuple[int, int], float] = {}
    declare_par_enseignant: dict[int, float] = defaultdict(float)
    for cle, groupe in par_ecue.items():
        volumes = volumes_declares(groupe)
        total = float(volumes["cm"]) + float(volumes["td"]) + float(volumes["tp"])
        declare_par_ecue[cle] = total
        declare_par_enseignant[cle[0]] += total

    deja_par_ecue: dict[tuple[int, int], float] = defaultdict(float)
    deja_par_enseignant: dict[int, float] = defaultdict(float)
    for seance in seances:
        duree = float(seance.duree or 0.0)
        cle = (seance.enseignant_id, seance.ecue_id)
        deja_par_ecue[cle] += duree
        deja_par_enseignant[seance.enseignant_id] += duree

    reste_par_ecue = {
        cle: max(0.0, total - deja_par_ecue[cle])
        for cle, total in declare_par_ecue.items()
    }
    reste_par_enseignant = {
        enseignant_id: max(0.0, total - deja_par_enseignant[enseignant_id])
        for enseignant_id, total in declare_par_enseignant.items()
    }
    noms_enseignants = {
        seance.enseignant_id: seance.enseignant.nom_affichage
        for seance in seances
        if seance.enseignant
    }
    for affectation in affectations:
        if affectation.enseignant:
            noms_enseignants.setdefault(
                affectation.enseignant_id, affectation.enseignant.nom_affichage
            )
    return reste_par_ecue, reste_par_enseignant, noms_enseignants


def completer_seances(db: Session, payload) -> dict:
    """Recopie les séances sources dans les semaines civiles suivantes."""
    mode = (payload.mode or "niveau").strip().lower()
    if mode not in MODES:
        raise HTTPException(400, "Mode d'affichage invalide")
    if mode != "global" and payload.cible_id is None:
        raise HTTPException(400, "Sélectionnez une cible pour compléter l'emploi du temps")

    reference, semestres = _semestres_affiches(db, payload)
    semaines_exclues = sorted(
        {int(numero) for numero in (payload.semaines_exclues or []) if int(numero) > payload.semaine}
    )
    lundi_source = lundi_semaine(reference, payload.semaine)
    sources = _seances_source(db, semestres, lundi_source, mode, payload.cible_id)
    if not sources:
        return {
            "creees": 0,
            "semaines": [],
            "semaines_exclues": semaines_exclues,
            "conflits": 0,
            "deja_presentes": 0,
            "budget_atteint": 0,
            "enseignants_limites": [],
            "message": (
                "Aucune séance (hors devoir et examen) ne correspond aux filtres "
                "de la semaine sélectionnée."
            ),
        }

    reste_par_ecue, reste_par_enseignant, noms_enseignants = _budgets_enseignants(
        db, semestres
    )
    occupations_enseignant, occupations_salle, occupations_groupe, existantes = _occupations(db)
    signatures = {
        _signature(seance, seance.semaine)
        for seance in existantes
        if seance.statut != "annulee"
    }

    lundi_max = max(lundi_semaine(s, s.semaines or 1) for s in semestres)
    creees = 0
    conflits = 0
    deja_presentes = 0
    budget_atteint = 0
    enseignants_limites: set[str] = set()
    semaines_creees: set[tuple[int, int]] = set()
    lundi_cible = lundi_source + timedelta(weeks=1)

    while lundi_cible <= lundi_max:
        # Les semaines exclues sont exprimées dans la numérotation du semestre
        # de référence, c'est-à-dire celle du filtre « Semaine » de l'interface.
        numero_reference = _semaines_par_lundi(
            db, lundi_cible, semestres=[reference]
        ).get(reference.id)
        if numero_reference is None or numero_reference in semaines_exclues:
            lundi_cible += timedelta(weeks=1)
            continue
        correspondances = _semaines_par_lundi(db, lundi_cible, semestres=semestres)
        for source in sources:
            numero = correspondances.get(source.semestre_id)
            if numero is None:
                continue
            signature = _signature(source, numero)
            if signature in signatures:
                deja_presentes += 1
                continue

            cle = (lundi_cible, source.creneau_id)
            groupe_ids = source.groupe_ids
            if (
                source.enseignant_id in occupations_enseignant[cle]
                or (source.salle_id and source.salle_id in occupations_salle[cle])
                or any(gid in occupations_groupe[cle] for gid in groupe_ids)
            ):
                conflits += 1
                continue

            duree = float(source.duree or 0.0)
            cle_ecue = (source.enseignant_id, source.ecue_id)
            reste_ecue = reste_par_ecue.get(cle_ecue, 0.0)
            reste_enseignant = reste_par_enseignant.get(source.enseignant_id, 0.0)
            if min(reste_ecue, reste_enseignant) + _EPS < duree:
                budget_atteint += 1
                nom = noms_enseignants.get(source.enseignant_id)
                if nom:
                    enseignants_limites.add(nom)
                continue

            nouvelle = Seance(
                semestre_id=source.semestre_id,
                semaine=numero,
                creneau_id=source.creneau_id,
                salle_id=source.salle_id,
                enseignant_id=source.enseignant_id,
                ecue_id=source.ecue_id,
                affectation_id=source.affectation_id,
                type_seance=source.type_seance,
                statut="planifiee",
                verrouillee=False,
                notes="",
                chapitre="",
                contenus="",
                groupes=list(source.groupes),
            )
            db.add(nouvelle)
            occupations_enseignant[cle].add(source.enseignant_id)
            if source.salle_id:
                occupations_salle[cle].add(source.salle_id)
            for gid in groupe_ids:
                occupations_groupe[cle].add(gid)
            signatures.add(signature)
            reste_par_ecue[cle_ecue] = reste_ecue - duree
            reste_par_enseignant[source.enseignant_id] = reste_enseignant - duree
            semaines_creees.add((source.semestre_id, numero))
            creees += 1
        lundi_cible += timedelta(weeks=1)

    if creees:
        db.commit()
    else:
        db.rollback()

    # Numéros de semaine ramenés au semestre de référence lorsque la grille
    # affiche plusieurs semestres de même parité.
    semaines_reference: set[int] = set()
    for semestre_id, numero in semaines_creees:
        semestre = next((s for s in semestres if s.id == semestre_id), None)
        if not semestre:
            continue
        lundi = lundi_semaine(semestre, numero)
        mapping = _semaines_par_lundi(db, lundi, semestres=[reference])
        semaines_reference.add(mapping.get(reference.id, numero))

    parties = []
    if creees:
        parties.append(f"{creees} séance(s) créée(s) dans les semaines suivantes.")
        if semaines_reference:
            parties.append(
                "Semaines : " + ", ".join(str(n) for n in sorted(semaines_reference)) + "."
            )
    else:
        parties.append("Aucune séance n'a pu être créée dans les semaines suivantes.")
    if budget_atteint:
        parties.append(
            f"{budget_atteint} ignorée(s) car le volume horaire affecté est atteint."
        )
    if conflits:
        parties.append(f"{conflits} ignorée(s) pour conflit de ressource.")
    if deja_presentes:
        parties.append(f"{deja_presentes} déjà présente(s).")
    if semaines_exclues:
        parties.append(
            "Semaine(s) exclue(s) : " + ", ".join(str(n) for n in semaines_exclues) + "."
        )
    if enseignants_limites:
        parties.append(
            "Volume atteint pour : " + ", ".join(sorted(enseignants_limites)) + "."
        )

    return {
        "creees": creees,
        "semaines": sorted(semaines_reference),
        "semaines_exclues": semaines_exclues,
        "conflits": conflits,
        "deja_presentes": deja_presentes,
        "budget_atteint": budget_atteint,
        "enseignants_limites": sorted(enseignants_limites),
        "message": " ".join(parties),
    }
