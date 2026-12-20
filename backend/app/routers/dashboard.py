"""Tableau de bord : indicateurs, charge hebdomadaire et alertes."""
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    Affectation,
    ECUE,
    Enseignant,
    Groupe,
    Niveau,
    Salle,
    Seance,
    Semestre,
    UE,
    Utilisateur,
)
from ..security import ROLE_ENSEIGNANT, utilisateur_courant
from ..seances_utils import filtrer_seances_comptables
from ..scheduler import JOURS
from .heures import annee_universitaire_courante, lignes_heures, semestres_periode

router = APIRouter(prefix="/api/tableau-de-bord", tags=["tableau de bord"])


def _semaine_courante(semestre: Optional[Semestre]) -> int:
    if not semestre:
        return 1
    aujourdhui = date.today()
    if aujourdhui < semestre.date_debut:
        return 1
    semaine = ((aujourdhui - semestre.date_debut).days // 7) + 1
    return max(1, min(semaine, semestre.semaines))


def _libelle_parite(parite: str) -> str:
    """Libellé d'une parité, identique à celui des filtres de l'interface."""
    if parite == "pairs":
        return "Pairs (2, 4, 6, 8, 10)"
    return "Impairs (1, 3, 5, 7, 9)"


@router.get("")
def tableau_de_bord(
    semestre_id: Optional[int] = None,
    semaine: Optional[int] = None,
    niveau_id: Optional[int] = None,
    parite: Optional[str] = None,
    annee: Optional[str] = None,
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(utilisateur_courant),
):
    """Indicateurs du tableau de bord.

    ``parite`` (« impairs » ou « pairs ») agrège tous les semestres de cette
    parité pour l'année demandée : les séances des semestres 1, 3, 5, 7, 9 (ou
    2, 4, 6, 8, 10) sont alors comptées ensemble. Sans parité, le comportement
    historique d'un semestre précis est conservé.
    """
    parite_demandee = (parite or "").strip().lower()
    if parite_demandee not in ("impairs", "pairs"):
        parite_demandee = ""
    annee_cible = annee or annee_universitaire_courante()

    if parite_demandee:
        semestres_cibles = semestres_periode(db, annee_cible, parite_demandee)
    else:
        principal = (
            db.get(Semestre, semestre_id)
            if semestre_id
            else db.query(Semestre).filter(Semestre.actif.is_(True)).first()
        )
        if not principal:
            principal = db.query(Semestre).first()
        semestres_cibles = [principal] if principal else []

    ids_semestres = [s.id for s in semestres_cibles if s.id]
    principal = semestres_cibles[0] if semestres_cibles else None

    requete = db.query(Seance).filter(Seance.semestre_id.in_(ids_semestres))
    if utilisateur.role == ROLE_ENSEIGNANT and utilisateur.enseignant_id:
        requete = requete.filter(Seance.enseignant_id == utilisateur.enseignant_id)
    # Les séances « Devoir » et « Examen » sont exclues de tous les
    # indicateurs (séances planifiées, heures, taux, charge et alertes).
    seances = filtrer_seances_comptables(requete.all())
    if niveau_id is not None:
        seances = [s for s in seances if niveau_id in s.niveau_ids]

    # Volumes horaires : même calcul que l'espace « Heures enseignants » et
    # ses exports PDF/CSV (volumes déclarés des affectations, heures effectuées
    # des séances). Le tableau de bord, la page Heures et les fichiers exportés
    # affichent ainsi toujours les mêmes totaux.
    lignes = lignes_heures(
        db,
        semestres_cibles,
        enseignant_id=(
            utilisateur.enseignant_id
            if utilisateur.role == ROLE_ENSEIGNANT
            else None
        ),
        niveau_id=niveau_id,
    )
    heures_planifiees = round(sum(l["planifiees"] for l in lignes), 1)
    heures_effectuees = round(sum(l["effectuees"] for l in lignes), 1)

    # Niveaux des semestres affichés, y compris les UE mutualisées, pour les
    # titres du tableau de bord. Avec un filtre de niveau, on ne renvoie que
    # celui qui est affiché.
    ues_semestre = (
        db.query(UE).filter(UE.semestre_id.in_(ids_semestres)).all()
        if ids_semestres
        else []
    )
    niveaux_par_id: dict[int, str] = {}
    for ue in ues_semestre:
        for niveau in [ue.niveau, *(ue.niveaux or [])]:
            if niveau and niveau.id and niveau.nom:
                niveaux_par_id.setdefault(niveau.id, niveau.nom)
    if niveau_id is not None:
        if niveau_id in niveaux_par_id:
            niveaux = [niveaux_par_id[niveau_id]]
        else:
            niveau = db.get(Niveau, niveau_id)
            niveaux = [niveau.nom] if niveau and niveau.nom else []
    else:
        niveaux = sorted(set(niveaux_par_id.values()))
    ues_affichees = ues_semestre
    if niveau_id is not None:
        ues_affichees = [ue for ue in ues_semestre if niveau_id in ue.niveau_ids]

    # La semaine choisie dans l'emploi du temps pilote le tableau de bord ;
    # sans choix explicite, on retombe sur la semaine du semestre principal.
    semaines_max = max((s.semaines for s in semestres_cibles), default=1)
    semaine_demandee = semaine or (_semaine_courante(principal) if principal else 1)
    semaine = max(1, min(semaine_demandee, semaines_max))
    # Une seule liste sert à la charge, au tableau et à la légende : les
    # totaux affichés ne peuvent ainsi pas diverger des lignes montrées.
    seances_semaine = [
        seance
        for seance in seances
        if seance.semaine == semaine and seance.statut != "annulee"
    ]
    charge_jours = {jour: 0.0 for jour in JOURS}
    for seance in seances_semaine:
        if seance.creneau:
            charge_jours[JOURS[seance.creneau.jour]] += seance.duree

    enseignant_filtre = None
    if utilisateur.role == ROLE_ENSEIGNANT and utilisateur.enseignant_id:
        enseignant_filtre = db.get(Enseignant, utilisateur.enseignant_id)

    classes = []
    for seance in sorted(
        seances_semaine,
        key=lambda s: (s.creneau.jour if s.creneau else 0, s.creneau.debut if s.creneau else ""),
    ):
        classes.append(
            {
                "id": seance.id,
                "jour": seance.creneau_jour,
                "debut": seance.creneau_debut,
                "fin": seance.creneau_fin,
                "niveau": seance.niveau_nom,
                "semestre": seance.semestre.nom if seance.semestre else "",
                "annee": seance.semestre.annee if seance.semestre else "",
                "semaine": seance.semaine,
                "ecue": seance.ecue_code,
                "ecue_nom": seance.ecue_nom,
                "type": seance.type_seance,
                "salle": seance.salle_nom,
                "enseignant": seance.enseignant_nom,
                "groupes": seance.groupes_noms,
                "statut": seance.statut,
            }
        )

    # Alertes
    alertes = []
    if utilisateur.role != ROLE_ENSEIGNANT:
        if semestres_cibles:
            ecues_ids = {ecue.id for ue in ues_affichees for ecue in ue.ecues}
            affectes_ids = {
                affectation.ecue_id
                for affectation in db.query(Affectation.ecue_id).filter(
                    Affectation.semestre_id.in_(ids_semestres)
                )
            }
            sans_affectation = len(ecues_ids - affectes_ids)
            if sans_affectation:
                alertes.append(
                    {
                        "type": "affectation",
                        "message": f"{sans_affectation} ECUE sans enseignant affecté",
                    }
                )
            groupes_cibles = db.query(Groupe).all()
            if niveau_id is not None:
                groupes_cibles = [
                    g for g in groupes_cibles if g.niveau_id == niveau_id
                ]
            ids_groupes_planifies = {
                groupe.id for seance in seances for groupe in seance.groupes
            }
            groupes_vides = [
                g for g in groupes_cibles if g.id not in ids_groupes_planifies
            ]
            if groupes_vides:
                alertes.append(
                    {
                        "type": "planning",
                        "message": f"{len(groupes_vides)} groupe(s) sans aucune séance planifiée",
                    }
                )

    if niveau_id is None:
        enseignants_indicateur = db.query(Enseignant).filter(
            Enseignant.actif.is_(True)
        ).count()
        groupes_indicateur = db.query(Groupe).count()
        salles_indicateur = db.query(Salle).count()
        ues_indicateur = (
            db.query(UE).filter(UE.semestre_id.in_(ids_semestres)).count()
            if ids_semestres
            else db.query(UE).count()
        )
        ecues_indicateur = (
            db.query(ECUE).filter(ECUE.semestre_id.in_(ids_semestres)).count()
            if ids_semestres
            else db.query(ECUE).count()
        )
    else:
        enseignants_indicateur = len({ligne["enseignant_id"] for ligne in lignes})
        groupes_indicateur = db.query(Groupe).filter(
            Groupe.niveau_id == niveau_id
        ).count()
        salles_indicateur = len({s.salle_id for s in seances if s.salle_id})
        ues_indicateur = len(ues_affichees)
        ecues_indicateur = sum(len(ue.ecues) for ue in ues_affichees)

    semestre_reponse = None
    if principal or parite_demandee:
        semestre_reponse = {
            "id": principal.id if principal else None,
            "ids": ids_semestres,
            "nom": (
                _libelle_parite(parite_demandee)
                if parite_demandee
                else (principal.nom if principal else "")
            ),
            "annee": annee_cible if parite_demandee else (principal.annee if principal else ""),
            "semaines": semaines_max,
            "niveaux": niveaux,
            "semestres": [
                {"id": s.id, "nom": s.nom, "annee": s.annee}
                for s in semestres_cibles
            ],
        }

    return {
        "semestre": semestre_reponse,
        "semaine_courante": semaine,
        "indicateurs": {
            "enseignants": enseignants_indicateur,
            "groupes": groupes_indicateur,
            "salles": salles_indicateur,
            "ues": ues_indicateur,
            "ecues": ecues_indicateur,
            "seances": len([s for s in seances if s.statut != "annulee"]),
            "heures_planifiees": heures_planifiees,
            "heures_effectuees": heures_effectuees,
            "taux_realisation": round(heures_effectuees / heures_planifiees * 100, 1)
            if heures_planifiees
            else 0,
        },
        "charge_jours": charge_jours,
        "resume_semaine": {
            "seances": len(seances_semaine),
            "heures": round(sum(seance.duree for seance in seances_semaine), 1),
            "semaine": semaine,
        },
        "prochaines_seances": classes,
        "alertes": alertes,
        "enseignant": {
            "nom": enseignant_filtre.nom_complet,
            "statut": enseignant_filtre.statut,
            "heures_dues": enseignant_filtre.heures_dues,
        }
        if enseignant_filtre
        else None,
    }
