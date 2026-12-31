"""Gestion des séances : consultation, création manuelle, verrouillage, statut."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload, selectinload

from ..complement import completer_seances
from ..suppression import supprimer_seances
from ..database import get_db
from ..models import Creneau, ECUE, Enseignant, Groupe, Niveau, Salle, Seance, Semestre, UE, Utilisateur
from ..models import Affectation
from ..schemas import (
    ComplementSeancesOut,
    ComplementSeancesRequest,
    SeanceCreate,
    SeanceOut,
    SeanceReguliereCreate,
    SeanceReguliereOut,
    SeanceUpdate,
    StatutUpdate,
    SuiviCoursUpdate,
    SupprimerSeancesOut,
    SupprimerSeancesRequest,
)
from ..scheduler import (
    conflits,
    conflits_existants,
    reparer_conflits,
    verifier_conflits,
)
from ..security import (
    ROLE_ADMIN,
    ROLE_ENSEIGNANT,
    ROLE_GESTIONNAIRE,
    ROLE_LECTEUR,
    ROLE_RESPONSABLE_CLASSE,
    admin_ou_gestionnaire,
    utilisateur_courant,
)

router = APIRouter(prefix="/api/seances", tags=["séances"])

STATUTS = {"planifiee", "effectuee", "annulee"}
TYPES = {"CM", "TD", "TP", "DEVOIR", "EXAMEN"}


def _groupes_effectifs(db: Session, payload) -> list[int]:
    """Groupes réellement concernés par la séance.

    Un CM mutualisé (CM commun) est dispensé à tous les groupes des niveaux
    concernés, même si le client n'en a envoyé qu'une partie. On complète donc
    systématiquement la sélection pour que l'emploi du temps affiche tous les
    groupes.
    """
    ids = list(dict.fromkeys(payload.groupe_ids or []))
    if payload.type_seance != "CM":
        return ids

    affectations = (
        db.query(Affectation)
        .filter(
            Affectation.ecue_id == payload.ecue_id,
            Affectation.enseignant_id == payload.enseignant_id,
            Affectation.semestre_id == payload.semestre_id,
            Affectation.cm_commun.is_(True),
        )
        .all()
    )
    if not affectations:
        return ids

    niveaux = {
        affectation.groupe.niveau_id
        for affectation in affectations
        if affectation.groupe and affectation.groupe.niveau_id
    }
    if not niveaux:
        ecue = db.get(ECUE, payload.ecue_id)
        if ecue and ecue.ue:
            niveaux.update(ecue.ue.niveau_ids)

    if niveaux:
        for groupe in db.query(Groupe).filter(Groupe.niveau_id.in_(niveaux)).all():
            if groupe.id not in ids:
                ids.append(groupe.id)
    return ids


def _valider_references(db: Session, payload):
    semestre = db.get(Semestre, payload.semestre_id)
    if not semestre:
        raise HTTPException(404, "Semestre introuvable")
    if payload.semaine < 1 or payload.semaine > semestre.semaines:
        raise HTTPException(400, f"La semaine doit être comprise entre 1 et {semestre.semaines}.")
    if not db.get(Creneau, payload.creneau_id):
        raise HTTPException(404, "Créneau introuvable")
    if not db.get(Enseignant, payload.enseignant_id):
        raise HTTPException(404, "Enseignant introuvable")
    if not db.get(ECUE, payload.ecue_id):
        raise HTTPException(404, "ECUE introuvable")
    if payload.salle_id and not db.get(Salle, payload.salle_id):
        raise HTTPException(404, "Salle introuvable")
    if payload.type_seance not in TYPES:
        raise HTTPException(400, "Type de séance invalide")
    if payload.statut not in STATUTS:
        raise HTTPException(400, "Statut invalide")
    ids = _groupes_effectifs(db, payload)
    groupes = db.query(Groupe).filter(Groupe.id.in_(ids)).all() if ids else []
    if len(groupes) != len(ids):
        raise HTTPException(400, "Un ou plusieurs groupes sont introuvables")
    return semestre, groupes


def _verifier_references(db: Session, payload, seance_id: Optional[int] = None):
    _, groupes = _valider_references(db, payload)
    verifier_conflits(
        db,
        semestre_id=payload.semestre_id,
        semaine=payload.semaine,
        creneau_id=payload.creneau_id,
        enseignant_id=payload.enseignant_id,
        salle_id=payload.salle_id,
        groupe_ids=[groupe.id for groupe in groupes],
        ignorer_id=seance_id,
    )
    return groupes


def _appliquer_groupes(seance: Seance, groupes: list[Groupe]):
    seance.groupes = groupes


def _inscriptions_utilisateur(db: Session, utilisateur: Utilisateur):
    """Inscriptions de l'étudiant (ou responsable de classe) connecté."""
    from ..models import Inscription

    if not utilisateur.etudiant_id:
        return []
    return (
        db.query(Inscription)
        .filter(Inscription.etudiant_id == utilisateur.etudiant_id)
        .all()
    )


def _seance_concerne_etudiant(db: Session, seance: Seance, inscriptions) -> bool:
    """Vrai quand la séance appartient à une classe de l'étudiant.

    On couvre les TD/TP par groupe et les CM mutualisés par niveau, dans la
    seule année d'inscription concernée.
    """
    if not inscriptions:
        return False
    semestre = db.get(Semestre, seance.semestre_id)
    if not semestre or not semestre.annee:
        return False
    groupes = set(seance.groupe_ids)
    for inscription in inscriptions:
        if inscription.annee != semestre.annee:
            continue
        if inscription.groupe_id and inscription.groupe_id in groupes:
            return True
        if inscription.niveau_id:
            ecue = db.get(ECUE, seance.ecue_id)
            if ecue and ecue.ue and inscription.niveau_id in ecue.ue.niveau_ids:
                return True
    return False


def _seance_concerne_responsable(db: Session, seance: Seance, inscriptions) -> bool:
    """Vrai quand la séance concerne le groupe du responsable de classe.

    Contrairement au simple lecteur, le responsable ne voit pas les séances
    des autres groupes du même niveau : les CM mutualisés restent inclus car
    ils portent aussi le groupe de l'étudiant.
    """
    if not inscriptions:
        return False
    semestre = db.get(Semestre, seance.semestre_id)
    if not semestre or not semestre.annee:
        return False
    groupes = set(seance.groupe_ids)
    return any(
        inscription.annee == semestre.annee
        and inscription.groupe_id
        and inscription.groupe_id in groupes
        for inscription in inscriptions
    )


def _restreindre_perimetre(
    requete,
    db: Session,
    utilisateur: Utilisateur,
    groupe_id: Optional[int] = None,
):
    """Limite une requête de séances au périmètre de l'utilisateur.

    Renvoie ``None`` lorsque l'utilisateur n'a accès à aucune séance.
    """
    if utilisateur.role == ROLE_ENSEIGNANT and utilisateur.enseignant_id:
        return requete.filter(Seance.enseignant_id == utilisateur.enseignant_id)
    if utilisateur.role == ROLE_RESPONSABLE_CLASSE:
        from sqlalchemy import and_, or_

        from ..models import Inscription

        if not utilisateur.etudiant_id:
            return None
        inscriptions = (
            db.query(Inscription)
            .filter(Inscription.etudiant_id == utilisateur.etudiant_id)
            .all()
        )
        groupes = {
            inscription.groupe_id
            for inscription in inscriptions
            if inscription.groupe_id is not None
        }
        if not groupes:
            return None
        if groupe_id and groupe_id not in groupes:
            return None
        conditions = [
            and_(
                Semestre.annee == inscription.annee,
                Seance.groupes.any(Groupe.id == inscription.groupe_id),
            )
            for inscription in inscriptions
            if inscription.groupe_id
        ]
        return requete.join(Semestre, Seance.semestre_id == Semestre.id).filter(
            or_(*conditions)
        )
    if utilisateur.role == ROLE_LECTEUR:
        from sqlalchemy import and_, or_

        from ..models import Inscription, Niveau, UE

        inscriptions = (
            db.query(Inscription)
            .filter(Inscription.etudiant_id == utilisateur.etudiant_id)
            .all()
            if utilisateur.etudiant_id
            else []
        )
        if not inscriptions:
            return None
        niveaux_etudiant = {
            i.niveau_id for i in inscriptions if i.niveau_id is not None
        }
        groupes_etudiant = {
            i.groupe_id for i in inscriptions if i.groupe_id is not None
        }
        if groupe_id:
            groupe_cible = db.get(Groupe, groupe_id)
            if groupe_cible is None:
                return None
            autorise = groupe_id in groupes_etudiant or (
                groupe_cible.niveau_id in niveaux_etudiant
            )
            if not autorise:
                return None

        # Chaque inscription ne donne accès qu'aux séances de son année. Un
        # étudiant peut consulter les emplois du temps des autres groupes de son
        # niveau pour la même année d'inscription.
        conditions = []
        annees_niveau = set()
        for inscription in inscriptions:
            if inscription.niveau_id:
                conditions.append(
                    and_(
                        Semestre.annee == inscription.annee,
                        Seance.ecue.has(
                            ECUE.ue.has(
                                UE.niveaux.any(Niveau.id == inscription.niveau_id)
                            )
                        ),
                    )
                )
            if inscription.groupe_id:
                conditions.append(
                    and_(
                        Semestre.annee == inscription.annee,
                        Seance.groupes.any(Groupe.id == inscription.groupe_id),
                    )
                )
        if not conditions:
            return None
        return requete.join(Semestre, Seance.semestre_id == Semestre.id).filter(
            or_(*conditions)
        )
    return requete


@router.get("", response_model=list[SeanceOut])
def lister_seances(
    semestre_id: Optional[int] = Query(None),
    semaine: Optional[int] = Query(None),
    groupe_id: Optional[int] = Query(None),
    enseignant_id: Optional[int] = Query(None),
    salle_id: Optional[int] = Query(None),
    statut: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(utilisateur_courant),
):
    requete = db.query(Seance).options(
        selectinload(Seance.groupes)
        .joinedload(Groupe.niveau)
        .joinedload(Niveau.filiere),
        joinedload(Seance.ecue)
        .joinedload(ECUE.ue)
        .joinedload(UE.niveau)
        .joinedload(Niveau.filiere),
        joinedload(Seance.creneau),
        joinedload(Seance.salle),
        joinedload(Seance.enseignant),
    )
    if semestre_id:
        requete = requete.filter(Seance.semestre_id == semestre_id)
    if semaine:
        requete = requete.filter(Seance.semaine == semaine)
    if enseignant_id:
        requete = requete.filter(Seance.enseignant_id == enseignant_id)
    if salle_id:
        requete = requete.filter(Seance.salle_id == salle_id)
    if statut:
        requete = requete.filter(Seance.statut == statut)
    if groupe_id:
        requete = requete.filter(Seance.groupes.any(Groupe.id == groupe_id))
    requete = _restreindre_perimetre(requete, db, utilisateur, groupe_id)
    if requete is None:
        return []
    return requete.order_by(Seance.semaine, Seance.creneau_id).all()


@router.get("/semaines")
def semaines_avec_seances(
    semestre_id: int = Query(...),
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(utilisateur_courant),
):
    """Semaines du semestre qui contiennent au moins une séance accessible.

    L'interface s'en sert pour ouvrir l'application sur la semaine courante
    qui contient réellement des données.
    """
    requete = db.query(Seance.semaine).filter(Seance.semestre_id == semestre_id)
    requete = _restreindre_perimetre(requete, db, utilisateur)
    if requete is None:
        return {"semaines": []}
    semaines = sorted({semaine for (semaine,) in requete.distinct().all()})
    return {"semaines": semaines}


@router.get("/semestres")
def semestres_avec_seances(
    enseignant_id: Optional[int] = Query(None),
    groupe_id: Optional[int] = Query(None),
    salle_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(utilisateur_courant),
):
    """Semestres où l'utilisateur a au moins une séance accessible.

    Un enseignant peut se retrouver avec des séances dans un semestre où il
    n'a pas d'affectation (séance créée par un administrateur). L'interface
    s'en sert pour rendre ce semestre sélectionnable, faute de quoi son
    emploi du temps paraît vide.
    """
    requete = db.query(Seance.semestre_id).filter(Seance.semestre_id.isnot(None))
    requete = _restreindre_perimetre(requete, db, utilisateur, groupe_id)
    if requete is None:
        return {"semestres": []}
    if enseignant_id is not None:
        requete = requete.filter(Seance.enseignant_id == enseignant_id)
    if salle_id is not None:
        requete = requete.filter(Seance.salle_id == salle_id)
    if groupe_id is not None:
        requete = requete.filter(Seance.groupes.any(Groupe.id == groupe_id))
    semestres = sorted(
        {semestre for (semestre,) in requete.distinct().all() if semestre}
    )
    return {"semestres": semestres}


@router.get("/conflits")
def lister_conflits(
    semestre_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    _: Utilisateur = Depends(admin_ou_gestionnaire),
):
    """Conflits actuels entre séances (salle, enseignant, groupe).

    Le contrôle porte sur tous les semestres dont la semaine civile recouvre
    celle de la séance : deux niveaux différents ne peuvent pas occuper la
    même salle au même moment.
    """
    detectes = conflits_existants(db, semestre_id=semestre_id)
    return {"conflits": detectes, "total": len(detectes)}


@router.post("/conflits/reparer")
def reparer_les_conflits(
    semestre_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    _: Utilisateur = Depends(admin_ou_gestionnaire),
):
    """Déplace les séances planifiées en conflit vers une salle ou un créneau libre.

    Les séances verrouillées, effectuées ou annulées ne sont jamais déplacées.
    """
    return reparer_conflits(db, semestre_id=semestre_id)


@router.get("/{seance_id}", response_model=SeanceOut)
def detail_seance(
    seance_id: int,
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(utilisateur_courant),
):
    seance = db.get(Seance, seance_id)
    if not seance:
        raise HTTPException(404, "Séance introuvable")
    if utilisateur.role == ROLE_RESPONSABLE_CLASSE:
        inscriptions = _inscriptions_utilisateur(db, utilisateur)
        if not _seance_concerne_responsable(db, seance, inscriptions):
            raise HTTPException(403, "Cette séance ne concerne pas votre classe.")
    elif utilisateur.role == ROLE_LECTEUR:
        inscriptions = _inscriptions_utilisateur(db, utilisateur)
        if not _seance_concerne_etudiant(db, seance, inscriptions):
            raise HTTPException(403, "Cette séance ne concerne pas votre groupe.")
    elif utilisateur.role == ROLE_ENSEIGNANT and utilisateur.enseignant_id:
        if seance.enseignant_id != utilisateur.enseignant_id:
            raise HTTPException(403, "Cette séance ne vous est pas affectée.")
    return seance


@router.post("", response_model=SeanceOut, status_code=201)
def creer_seance(
    payload: SeanceCreate,
    db: Session = Depends(get_db),
    _: Utilisateur = Depends(admin_ou_gestionnaire),
):
    groupes = _verifier_references(db, payload)
    seance = Seance(**payload.model_dump(exclude={"groupe_ids"}))
    _appliquer_groupes(seance, groupes)
    db.add(seance)
    db.commit()
    db.refresh(seance)
    return seance


@router.post("/reguliere", response_model=SeanceReguliereOut, status_code=201)
def creer_seances_regulieres(
    payload: SeanceReguliereCreate,
    db: Session = Depends(get_db),
    _: Utilisateur = Depends(admin_ou_gestionnaire),
):
    """Crée la même séance sur plusieurs semaines consécutives.

    Chaque semaine est matérialisée par une séance indépendante : supprimer ou
    annuler la séance d'une semaine ne touche pas aux autres semaines.
    """
    semestre, groupes = _valider_references(db, payload)
    if payload.semaine_fin is not None and payload.semaine_fin < payload.semaine:
        raise HTTPException(400, "La semaine de fin doit être postérieure à la semaine de début.")
    fin = min(payload.semaine_fin or semestre.semaines, semestre.semaines)

    donnees = payload.model_dump(exclude={"groupe_ids", "semaine_fin"})
    semaines_creees: list[int] = []
    conflits_semaines: list[dict] = []

    for semaine in range(payload.semaine, fin + 1):
        messages = conflits(
            db,
            semestre_id=payload.semestre_id,
            semaine=semaine,
            creneau_id=payload.creneau_id,
            enseignant_id=payload.enseignant_id,
            salle_id=payload.salle_id,
            groupe_ids=[groupe.id for groupe in groupes],
        )
        if messages:
            conflits_semaines.append({"semaine": semaine, "messages": messages})
            continue
        seance = Seance(**{**donnees, "semaine": semaine})
        _appliquer_groupes(seance, groupes)
        db.add(seance)
        semaines_creees.append(semaine)

    if not semaines_creees:
        db.rollback()
        details = " ".join(
            f"Semaine {conflit['semaine']} : {' '.join(conflit['messages'])}"
            for conflit in conflits_semaines[:3]
        )
        raise HTTPException(409, f"Aucune séance n'a pu être créée. {details}".strip())

    db.commit()
    message = (
        f"{len(semaines_creees)} séance(s) créée(s) de la semaine {semaines_creees[0]} "
        f"à {semaines_creees[-1]}."
    )
    if conflits_semaines:
        message += f" {len(conflits_semaines)} semaine(s) ignorée(s) pour cause de conflit."
    return {
        "creees": len(semaines_creees),
        "semaines": semaines_creees,
        "conflits": conflits_semaines,
        "message": message,
    }


@router.post("/completer", response_model=ComplementSeancesOut)
def completer_emploi_du_temps(
    payload: ComplementSeancesRequest,
    db: Session = Depends(get_db),
    _: Utilisateur = Depends(admin_ou_gestionnaire),
):
    """Répète les séances de la semaine affichée dans les semaines restantes.

    Les filtres en cours (Affichage/cible, Niveau, Semaine, parité) déterminent
    les séances modèle. Les semaines exclues par l'utilisateur sont ignorées.
    Chaque copie respecte les conflits de ressources et le volume horaire total
    affecté à chaque enseignant.
    """
    return completer_seances(db, payload)


@router.post("/supprimer", response_model=SupprimerSeancesOut)
def supprimer_emploi_du_temps(
    payload: SupprimerSeancesRequest,
    db: Session = Depends(get_db),
    _: Utilisateur = Depends(admin_ou_gestionnaire),
):
    """Supprime les séances planifiées non verrouillées des semaines cochées.

    Les séances annulées, effectuées ou verrouillées sont conservées. Les
    filtres en cours (Affichage/cible, Niveau, Semaine, parité) limitent le
    périmètre comme pour « Completer ».
    """
    return supprimer_seances(db, payload)


@router.put("/{seance_id}", response_model=SeanceOut)
def modifier_seance(
    seance_id: int,
    payload: SeanceUpdate,
    db: Session = Depends(get_db),
    _: Utilisateur = Depends(admin_ou_gestionnaire),
):
    seance = db.get(Seance, seance_id)
    if not seance:
        raise HTTPException(404, "Séance introuvable")
    if seance.verrouillee:
        raise HTTPException(400, "Cette séance est verrouillée. Déverrouillez-la pour la modifier.")
    if seance.statut == "effectuee":
        raise HTTPException(
            400,
            "Une séance effectuée ne peut plus être modifiée. Repassez-la en « planifiée » pour la corriger.",
        )

    donnees = payload.model_dump(exclude_unset=True)
    donnees.pop("groupe_ids", None)
    fusion = {
        "semestre_id": seance.semestre_id,
        "semaine": seance.semaine,
        "creneau_id": seance.creneau_id,
        "salle_id": seance.salle_id,
        "enseignant_id": seance.enseignant_id,
        "ecue_id": seance.ecue_id,
        "affectation_id": seance.affectation_id,
        "type_seance": seance.type_seance,
        "statut": seance.statut,
        "verrouillee": seance.verrouillee,
        "notes": seance.notes or "",
        "groupe_ids": [g.id for g in seance.groupes],
        **donnees,
    }
    if payload.groupe_ids is not None:
        fusion["groupe_ids"] = payload.groupe_ids
    from ..schemas import SeanceCreate

    groupes = _verifier_references(db, SeanceCreate(**fusion), seance_id=seance_id)
    for cle, valeur in donnees.items():
        setattr(seance, cle, valeur)
    # Les groupes effectifs incluent tous ceux d'un CM mutualisé, y compris
    # lorsque seul le type de séance a été modifié.
    _appliquer_groupes(seance, groupes)
    db.commit()
    db.refresh(seance)
    return seance


@router.delete("/{seance_id}")
def supprimer_seance(
    seance_id: int,
    db: Session = Depends(get_db),
    _: Utilisateur = Depends(admin_ou_gestionnaire),
):
    seance = db.get(Seance, seance_id)
    if not seance:
        raise HTTPException(404, "Séance introuvable")
    if seance.verrouillee:
        raise HTTPException(400, "Cette séance est verrouillée. Déverrouillez-la pour la supprimer.")
    if seance.statut == "effectuee":
        raise HTTPException(
            400,
            "Une séance effectuée ne peut pas être supprimée. Repassez-la en « planifiée » pour la supprimer.",
        )
    db.delete(seance)
    db.commit()
    return {"ok": True, "message": "Séance supprimée"}


@router.post("/{seance_id}/verrouiller", response_model=SeanceOut)
def verrouiller_seance(
    seance_id: int,
    payload: dict,
    db: Session = Depends(get_db),
    _: Utilisateur = Depends(admin_ou_gestionnaire),
):
    seance = db.get(Seance, seance_id)
    if not seance:
        raise HTTPException(404, "Séance introuvable")
    seance.verrouillee = bool(payload.get("verrouillee", True))
    db.commit()
    db.refresh(seance)
    return seance


@router.post("/{seance_id}/statut", response_model=SeanceOut)
def changer_statut(
    seance_id: int,
    payload: StatutUpdate,
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(utilisateur_courant),
):
    seance = db.get(Seance, seance_id)
    if not seance:
        raise HTTPException(404, "Séance introuvable")
    if payload.statut not in STATUTS:
        raise HTTPException(400, "Statut invalide")
    if utilisateur.role == ROLE_RESPONSABLE_CLASSE:
        inscriptions = _inscriptions_utilisateur(db, utilisateur)
        if not _seance_concerne_responsable(db, seance, inscriptions):
            raise HTTPException(403, "Cette séance ne concerne pas votre classe")
        if payload.statut != "effectuee":
            raise HTTPException(403, "Vous pouvez seulement marquer une séance comme effectuée")
        if seance.statut == "annulee":
            raise HTTPException(403, "Vous ne pouvez pas marquer une séance annulée comme effectuée")
        if seance.verrouillee:
            raise HTTPException(403, "Cette séance est verrouillée")
    elif utilisateur.role == ROLE_ENSEIGNANT:
        if utilisateur.enseignant_id != seance.enseignant_id:
            raise HTTPException(403, "Vous ne pouvez modifier que vos propres séances")
    elif utilisateur.role not in (ROLE_ADMIN, ROLE_GESTIONNAIRE):
        raise HTTPException(403, "Action non autorisée")
    seance.statut = payload.statut
    db.commit()
    db.refresh(seance)
    return seance


@router.post("/{seance_id}/suivi-cours", response_model=SeanceOut)
def enregistrer_suivi_cours(
    seance_id: int,
    payload: SuiviCoursUpdate,
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(utilisateur_courant),
):
    seance = db.get(Seance, seance_id)
    if not seance:
        raise HTTPException(404, "Séance introuvable")
    if utilisateur.role == ROLE_RESPONSABLE_CLASSE:
        inscriptions = _inscriptions_utilisateur(db, utilisateur)
        if not _seance_concerne_responsable(db, seance, inscriptions):
            raise HTTPException(403, "Cette séance ne concerne pas votre classe")
    elif utilisateur.role == ROLE_ENSEIGNANT:
        if utilisateur.enseignant_id != seance.enseignant_id:
            raise HTTPException(403, "Vous ne pouvez renseigner que vos propres séances")
    elif utilisateur.role not in (ROLE_ADMIN, ROLE_GESTIONNAIRE):
        raise HTTPException(403, "Action non autorisée")
    seance.chapitre = (payload.chapitre or "").strip()
    seance.contenus = (payload.contenus or "").strip()
    db.commit()
    db.refresh(seance)
    return seance
