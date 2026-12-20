"""Génération de documents administratifs (rapport pédagogique et d'activités)."""
from __future__ import annotations

import json
import logging
import time
from copy import deepcopy
from datetime import datetime
from io import BytesIO
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import text as sql_text
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import (
    Affectation,
    Deliberation,
    Departement,
    ECUE,
    Enseignant,
    Etudiant,
    Evaluation,
    Filiere,
    Groupe,
    Inscription,
    Niveau,
    Parametre,
    ResultatSemestre,
    Seance,
    Semestre,
    UE,
    Surveillance,
)
from ..security import admin_ou_gestionnaire
from ..seances_utils import filtrer_seances_comptables

router = APIRouter(prefix="/api/documents-admin", tags=["documents-admin"])
logger = logging.getLogger(__name__)

MODELE_RAPPORT = (
    Path(__file__).resolve().parents[1]
    / "templates"
    / "Modele_Rapport_Pedagogique_Activites_Universitaires.docx"
)
if not MODELE_RAPPORT.exists():
    MODELE_RAPPORT = (
        Path(__file__).resolve().parents[3]
        / "docs"
        / "Modele_Rapport_Pedagogique_Activites_Universitaires.docx"
    )
LOGO_CIAR = Path(__file__).resolve().parents[1] / "templates" / "logo_ciar.png"
CLE_PARAMETRES = "rapport_pedagogique_parametres"
_COLONNE_VALEUR_ELARGIE = False


def _assurer_parametre_valeur_text(db: Session) -> None:
    global _COLONNE_VALEUR_ELARGIE
    if _COLONNE_VALEUR_ELARGIE:
        return
    try:
        bind = db.get_bind()
        if bind and bind.dialect.name == "postgresql":
            db.execute(sql_text("ALTER TABLE parametres ALTER COLUMN valeur TYPE TEXT"))
            db.commit()
        _COLONNE_VALEUR_ELARGIE = True
    except Exception:
        db.rollback()
        # ne pas bloquer la sauvegarde si l'ALTER échoue (colonne déjà TEXT, droits, etc.)
        _COLONNE_VALEUR_ELARGIE = True


class LigneTable(BaseModel):
    valeurs: list[str] = Field(default_factory=list)


class SectionParametree(BaseModel):
    texte: str = ""
    lignes: list[LigneTable] = Field(default_factory=list)


class ParametresRapport(BaseModel):
    etablissement: str = "CIAR-Mali"
    structure: str = ""
    responsable_nom: str = ""
    responsable_fonction: str = ""
    destinataire: str = "Direction / Conseil pédagogique"
    ville_signature: str = "Bamako"
    annee: str = ""
    periode: str = ""
    faits_marquants: str = ""
    decisions_attendues: str = ""
    missions: str = ""
    objectifs_assignes: list[LigneTable] = Field(default_factory=list)
    innovations_pedagogiques: str = ""
    analyse_resultats: str = ""
    mesures_amelioration: str = ""
    encadrement: SectionParametree = Field(default_factory=SectionParametree)
    suivi_stages: str = ""
    assiduite: str = ""
    recherche: SectionParametree = Field(default_factory=SectionParametree)
    productions_scientifiques: str = ""
    projets_valorisation: str = ""
    institutionnel: SectionParametree = Field(default_factory=SectionParametree)
    partenaires: str = ""
    communication: str = ""
    ressources_humaines: SectionParametree = Field(default_factory=SectionParametree)
    infrastructures: SectionParametree = Field(default_factory=SectionParametree)
    budget: SectionParametree = Field(default_factory=SectionParametree)
    difficultes: list[LigneTable] = Field(default_factory=list)
    plan_action: list[LigneTable] = Field(default_factory=list)
    priorites_pedagogique: str = ""
    priorites_scientifique: str = ""
    priorites_rh: str = ""
    priorites_partenariale: str = ""
    conclusion: str = ""
    recommandations: list[str] = Field(default_factory=list)


def _defaut_parametres() -> dict:
    return ParametresRapport().model_dump()


def _charger_parametres(db: Session, annee: str = "") -> dict:
    param = db.get(Parametre, CLE_PARAMETRES)
    valeurs = _defaut_parametres()
    if param and param.valeur:
        try:
            brut = json.loads(param.valeur)
            if isinstance(brut, dict):
                # support stockage global ou par année
                if annee and isinstance(brut.get("par_annee"), dict) and isinstance(brut["par_annee"].get(annee), dict):
                    valeurs.update(brut["par_annee"][annee])
                else:
                    # format plat
                    for k, v in brut.items():
                        if k != "par_annee":
                            valeurs[k] = v
        except Exception:
            pass
    if annee and not valeurs.get("annee"):
        valeurs["annee"] = annee
    return valeurs


def _sauver_parametres(db: Session, payload: dict, annee: str = "") -> None:
    _assurer_parametre_valeur_text(db)
    param = db.get(Parametre, CLE_PARAMETRES)
    brut = {}
    if param and param.valeur:
        try:
            charge = json.loads(param.valeur)
            if isinstance(charge, dict):
                brut = charge
        except Exception:
            brut = {}
    if annee:
        par_annee = brut.get("par_annee")
        if not isinstance(par_annee, dict):
            par_annee = {}
        par_annee[annee] = payload
        brut["par_annee"] = par_annee
    else:
        brut.update({k: v for k, v in payload.items() if k != "par_annee"})
    if param is None:
        param = Parametre(cle=CLE_PARAMETRES, valeur=json.dumps(brut, ensure_ascii=False))
        db.add(param)
    else:
        param.valeur = json.dumps(brut, ensure_ascii=False)
    db.commit()


def _annee_courante(annees: list[str]) -> str:
    """Choisit l'année universitaire courante parmi les années disponibles."""
    if not annees:
        return ""
    now = datetime.now()
    debut = now.year if now.month >= 8 else now.year - 1
    candidate = f"{debut}-{debut + 1}"
    if candidate in annees:
        return candidate
    # fallback: année contenant l'année calendaire courante, sinon la plus récente
    for a in annees:
        if str(now.year) in str(a):
            return a
    return annees[0]


def _annees_disponibles(db: Session) -> list[str]:
    annees = {str(s.annee) for s in db.query(Semestre).all() if s.annee}
    return sorted(annees, reverse=True)


def _semestres_annee(db: Session, annee: str) -> list[Semestre]:
    return (
        db.query(Semestre)
        .filter(Semestre.annee == annee)
        .order_by(Semestre.nom.asc())
        .all()
    )


def _nom_structure(db: Session) -> str:
    deps = db.query(Departement).order_by(Departement.nom.asc()).all()
    noms = [d.nom for d in deps if d.nom]
    if not noms:
        return "CIAR-Mali"
    if len(noms) == 1:
        return noms[0]
    return "CIAR-Mali / " + ", ".join(noms[:3]) + ("..." if len(noms) > 3 else "")


def _est_permanent(enseignant: Enseignant) -> bool:
    texte = f"{getattr(enseignant, 'statut', '') or ''} {enseignant.grade or ''}".lower()
    return "permanent" in texte


def _numero_semestre(semestre: Semestre) -> int | None:
    nom = (semestre.nom or "").strip().lower()
    # cherche le dernier nombre dans le nom (ex: "Semestre 2", "S2")
    import re
    m = re.findall(r"(\d+)", nom)
    if not m:
        return None
    try:
        return int(m[-1])
    except Exception:
        return None


def _filtrer_semestres(semestres: list[Semestre], semestre_filtre: str) -> list[Semestre]:
    filtre = (semestre_filtre or "tous").strip().lower()
    if filtre in ("", "tous", "all"):
        return list(semestres)
    if filtre in ("impairs", "impair", "odd"):
        return [s for s in semestres if (_numero_semestre(s) or 0) % 2 == 1]
    if filtre in ("pairs", "pair", "even"):
        return [s for s in semestres if (_numero_semestre(s) is not None and (_numero_semestre(s) or 0) % 2 == 0)]
    if filtre.startswith("semestre:"):
        raw = filtre.split(":", 1)[1].strip()
        if raw.isdigit():
            sid = int(raw)
            return [s for s in semestres if s.id == sid]
        return [s for s in semestres if (s.nom or "").strip().lower() == raw]
    # valeur brute = nom ou id
    if filtre.isdigit():
        sid = int(filtre)
        return [s for s in semestres if s.id == sid]
    return [s for s in semestres if (s.nom or "").strip().lower() == filtre] or list(semestres)


def _normaliser_niveau_ids(niveau_ids) -> list[int]:
    if not niveau_ids:
        return []
    out = []
    for v in niveau_ids:
        try:
            iv = int(v)
            if iv > 0:
                out.append(iv)
        except Exception:
            continue
    return out


def _calcul_stats(db: Session, annee: str, semestre_filtre: str = "tous", niveau_ids: list[int] | None = None) -> dict:
    semestres_annee = _semestres_annee(db, annee)
    semestres = _filtrer_semestres(semestres_annee, semestre_filtre)
    sem_ids = [s.id for s in semestres]
    niveau_ids = _normaliser_niveau_ids(niveau_ids)

    enseignants = db.query(Enseignant).all()
    nb_ens = len(enseignants)
    nb_perm = sum(1 for e in enseignants if _est_permanent(e))
    nb_vac = nb_ens - nb_perm

    niveaux = db.query(Niveau).all()
    niveau_map = {n.id: n for n in niveaux}

    # Un étudiant inscrit dans un niveau supérieur ne doit pas être compté
    # dans un niveau inférieur (ex. MPSI 2 après MPSI 1). On identifie les
    # niveaux strictement supérieurs de chaque filière, puis on écarte les
    # inscriptions des niveaux inférieurs avant tout comptage.
    niveaux_superieurs: dict[int, set[int]] = {}
    for niv in niveaux:
        if not niv or not niv.id:
            continue
        niveaux_superieurs[niv.id] = {
            n.id
            for n in niveaux
            if n.id != niv.id
            and n.filiere_id
            and niv.filiere_id
            and n.filiere_id == niv.filiere_id
            and (n.ordre or 0) > (niv.ordre or 0)
        }

    toutes_inscriptions = db.query(Inscription).all()
    inscriptions_par_etudiant: dict[int, list[Inscription]] = {}
    for ins in toutes_inscriptions:
        inscriptions_par_etudiant.setdefault(ins.etudiant_id, []).append(ins)

    def _inscription_dans_niveau_inferieur(ins: Inscription) -> bool:
        """Vrai si l'étudiant est aussi inscrit dans un niveau supérieur."""
        niv = niveau_map.get(ins.niveau_id)
        if not niv or not niv.id:
            return False
        superieurs = niveaux_superieurs.get(niv.id) or set()
        if not superieurs:
            return False
        for autre in inscriptions_par_etudiant.get(ins.etudiant_id, []):
            if autre.id == ins.id or autre.niveau_id not in superieurs:
                continue
            # Deux inscriptions pour la même année universitaire dans deux
            # niveaux de la même filière signifient que l'étudiant appartient
            # au niveau supérieur, pas au niveau inférieur.
            if (autre.annee or "") == (ins.annee or ""):
                return True
        return False

    ins_q = db.query(Inscription)
    if annee:
        ins_q = ins_q.filter(Inscription.annee == annee)
    if niveau_ids:
        ins_q = ins_q.filter(Inscription.niveau_id.in_(niveau_ids))
    inscriptions = [
        ins for ins in ins_q.all()
        if not _inscription_dans_niveau_inferieur(ins)
    ]
    etudiant_ids = {i.etudiant_id for i in inscriptions}
    nb_inscrits = len(etudiant_ids)
    inscrits_par_niveau: dict[int, int] = {}
    for ins in inscriptions:
        if ins.niveau_id:
            inscrits_par_niveau[ins.niveau_id] = inscrits_par_niveau.get(ins.niveau_id, 0) + 1

    filieres = db.query(Filiere).all()
    niveaux_scope = [n for n in niveaux if n.id in niveau_ids] if niveau_ids else niveaux
    # Formations = uniquement les filières rattachées aux niveaux sélectionnés
    if niveau_ids:
        filiere_ids_scope = {n.filiere_id for n in niveaux_scope if n.filiere_id}
        filieres_scope = [f for f in filieres if f.id in filiere_ids_scope]
    else:
        filieres_scope = filieres
    formations = ", ".join(sorted({f.nom for f in filieres_scope if f.nom})) or "[Formations]"
    niveaux_txt = ", ".join(sorted({n.nom for n in niveaux_scope if n.nom})) or "[Niveaux]"

    filiere_par_id = {f.id: f for f in filieres if f.id}
    noms_niveaux = [n.nom for n in niveaux_scope if n.nom]
    niveaux_selectionnes = []
    if niveau_ids:
        for niv in niveaux_scope:
            if not niv or not niv.id:
                continue
            fil = filiere_par_id.get(niv.filiere_id)
            libelle = niv.nom or f"Niveau {niv.id}"
            if noms_niveaux.count(niv.nom) > 1 and fil and fil.nom:
                libelle = f"{libelle} ({fil.nom})"
            niveaux_selectionnes.append({
                "id": niv.id,
                "nom": libelle,
                "nom_brut": niv.nom or "",
                "filiere": fil.nom if fil and fil.nom else "",
            })

    # séances / heures — les séances « Devoir » et « Examen » restent visibles
    # dans le planning mais ne sont pas comptabilisées dans les indicateurs.
    q = db.query(Seance).options(joinedload(Seance.creneau))
    if sem_ids:
        q = q.filter(Seance.semestre_id.in_(sem_ids))
    seances = filtrer_seances_comptables(q.all())

    # map groupe -> niveau
    groupe_niveau = {}
    groupe_niveau_id = {}
    for g in db.query(Groupe).all():
        niv = niveau_map.get(g.niveau_id)
        groupe_niveau[g.id] = niv.nom if niv else ""
        groupe_niveau_id[g.id] = g.niveau_id

    def _seance_niveau_ids(seance: Seance) -> set[int]:
        ids = set()
        for g in (seance.groupes or []):
            nid = groupe_niveau_id.get(g.id)
            if nid:
                ids.add(nid)
        return ids

    if niveau_ids:
        niveau_ids_set = set(niveau_ids)
        # ne garder que les séances rattachées aux niveaux sélectionnés
        seances = [s for s in seances if _seance_niveau_ids(s) & niveau_ids_set]

    prevues = list(seances)
    realisees = [s for s in seances if (s.statut or "").lower() == "effectuee"]

    def heures(items):
        total = 0.0
        for s in items:
            c = s.creneau
            if not c or not c.debut or not c.fin:
                continue
            try:
                fmt = "%H:%M"
                d1 = datetime.strptime(c.debut, fmt)
                d2 = datetime.strptime(c.fin, fmt)
                total += max((d2 - d1).total_seconds() / 3600.0, 0.0)
            except Exception:
                continue
        return total

    # Totaux heures affectées / effectuées : source canonique (affectations + séances),
    # filtrée par semestres sélectionnés + niveaux sélectionnés + année.
    # Les données sont chargées UNE seule fois puis réutilisées pour chaque niveau,
    # au lieu de relancer les mêmes requêtes SQL pour chaque niveau.
    try:
        from .heures import charger_source_heures, lignes_heures
        source_h = charger_source_heures(db, semestres)
        lignes_h = lignes_heures(db, semestres, _source=source_h)
        niveaux_exec = niveaux_scope if niveau_ids else niveaux
        lignes_par_niveau = {
            niv.id: lignes_heures(db, semestres, niveau_id=niv.id, _source=source_h)
            for niv in niveaux_exec
            if niv and niv.id
        }
        if not niveau_ids:
            h_prevues = round(sum(float(l.get("planifiees") or 0) for l in lignes_h), 1)
            h_realisees = round(sum(float(l.get("effectuees") or 0) for l in lignes_h), 1)
        else:
            seen = set()
            h_prevues = 0.0
            h_realisees = 0.0
            for nid in niveau_ids:
                for l in lignes_par_niveau.get(nid, []):
                    ens = l.get("enseignant_id")
                    for ec in (l.get("ecues") or []):
                        key = (ens, ec.get("code"), ec.get("nom"))
                        if key in seen:
                            continue
                        seen.add(key)
                        h_prevues += float(ec.get("planifiees") or 0)
                        h_realisees += float(ec.get("effectuees") or 0)
            h_prevues = round(h_prevues, 1)
            h_realisees = round(h_realisees, 1)
    except Exception:
        h_prevues = heures(prevues)
        h_realisees = heures(realisees)
    taux_exec = round((h_realisees / h_prevues * 100), 1) if h_prevues else 0.0

    # par type (basé sur les séances filtrées)
    par_type = {}
    for t in ["CM", "TD", "TP"]:
        p_list = [s for s in prevues if (s.type_seance or "").upper() == t]
        r_list = [s for s in realisees if (s.type_seance or "").upper() == t]
        par_type[t] = {"prevues": round(heures(p_list), 1), "realisees": round(heures(r_list), 1)}

    # évaluations — charger ECUE/UE avec elles pour éviter un N+1 sur base distante
    eval_q = db.query(Evaluation).options(
        joinedload(Evaluation.ecue).joinedload(ECUE.ue)
    )
    if sem_ids:
        eval_q = eval_q.filter(Evaluation.semestre_id.in_(sem_ids))
    evaluations = eval_q.all()
    if niveau_ids:
        # filtrer par niveau via ECUE->UE->niveau_id quand disponible
        niveau_ids_set = set(niveau_ids)
        filtered = []
        for ev in evaluations:
            ecue = getattr(ev, "ecue", None)
            ue = getattr(ecue, "ue", None) if ecue else None
            nid = getattr(ue, "niveau_id", None)
            if nid is None or nid in niveau_ids_set:
                filtered.append(ev)
        evaluations = filtered
    nb_evals = len(evaluations)

    # surveillances (espace Surveillances) pour le calendrier académique / évaluations
    surveillances = []
    try:
        surv_q = db.query(Surveillance)
        if sem_ids:
            surv_q = surv_q.filter(Surveillance.semestre_id.in_(sem_ids))
        if niveau_ids:
            surv_q = surv_q.filter((Surveillance.niveau_id.in_(niveau_ids)) | (Surveillance.niveau_id == None))
        surveillances = surv_q.order_by(Surveillance.date_evaluation.asc()).all()
    except Exception:
        surveillances = []

    def _fmt_date(d):
        try:
            return d.strftime("%d/%m/%Y") if d else ""
        except Exception:
            return str(d or "")

    def _resume_surv(items):
        if not items:
            return "—", "—", "Aucune surveillance enregistrée"
        dates = [i.date_evaluation for i in items if getattr(i, "date_evaluation", None)]
        prevue = ""
        if dates:
            dmin, dmax = min(dates), max(dates)
            prevue = _fmt_date(dmin) if dmin == dmax else f"{_fmt_date(dmin)} au {_fmt_date(dmax)}"
        effective = prevue
        obs = f"{len(items)} surveillance(s)"
        return prevue or "—", effective or "—", obs

    surv_par_type = {"cc": [], "examen": [], "rattrapage": [], "soutenance": []}
    for sv in surveillances:
        t = (getattr(sv, "type_evaluation", "") or "").strip().lower()
        if "rattr" in t or "session 2" in t:
            surv_par_type["rattrapage"].append(sv)
        elif "sout" in t:
            surv_par_type["soutenance"].append(sv)
        elif "cc" in t or "contr" in t or "continu" in t:
            surv_par_type["cc"].append(sv)
        else:
            surv_par_type["examen"].append(sv)
    calendrier_eval = {
        "cc": _resume_surv(surv_par_type["cc"]),
        "examen": _resume_surv(surv_par_type["examen"]),
        "rattrapage": _resume_surv(surv_par_type["rattrapage"]),
        "soutenance": _resume_surv(surv_par_type["soutenance"]),
    }

    # Résultats de délibération : on respecte le filtre semestre choisi dans
    # l'écran. Avec « Tous les semestres », l'admission exige la validation de
    # chaque semestre de l'année (ex. Semestre 5 ET Semestre 6 pour Cycle
    # ingénieur 1) ; avec une sélection partielle, seuls les semestres
    # sélectionnés sont pris en compte.
    ins_map = {i.id: i for i in inscriptions}
    niveau_ids_set = set(niveau_ids) if niveau_ids else None
    semestres_selectionnes_ids = {s.id for s in semestres if s.id}
    resultats = []
    try:
        if ins_map and semestres_selectionnes_ids:
            resultats = (
                db.query(ResultatSemestre)
                .filter(ResultatSemestre.inscription_id.in_(list(ins_map)))
                .filter(ResultatSemestre.semestre_id.in_(list(semestres_selectionnes_ids)))
                .all()
            )
    except Exception:
        resultats = []

    NON_FINAL = {"", "EN ATTENTE", "EN_COURS", "EN COURS", "PAS DE DECISION", "NON RENSEIGNE"}
    ADMIS_DECISIONS = {
        "ADMIS", "ADMISE", "VALIDE", "VALIDÉ", "VALIDEE",
        "ADMIS SOUS RÉSERVE", "ADMIS SOUS RESERVE",
    }

    def _decision(r) -> str:
        return (getattr(r, "decision", None) or getattr(r, "statut", None) or "").strip().upper()

    # Dernière décision de chaque semestre : session la plus élevée (2 = après
    # rattrapage), puis identifiant le plus récent en cas de recalcul.
    par_semestre: dict[tuple[int, int], list] = {}
    for r in resultats:
        key = (getattr(r, "inscription_id", None), getattr(r, "semestre_id", None))
        if key[0] is None or key[1] is None:
            continue
        par_semestre.setdefault(key, []).append(r)
    decision_par_semestre: dict[tuple[int, int], str] = {}
    for key, rows in par_semestre.items():
        finals = [r for r in rows if _decision(r) not in NON_FINAL]
        pool = finals or rows
        meilleur = max(pool, key=lambda r: ((getattr(r, "session", 0) or 0), (getattr(r, "id", 0) or 0)))
        decision_par_semestre[key] = _decision(meilleur)

    decisions_par_inscription: dict[int, list[str]] = {}
    for (iid, _sid), decision in decision_par_semestre.items():
        decisions_par_inscription.setdefault(iid, []).append(decision)

    par_niveau = {}
    for ins in inscriptions:
        if niveau_ids_set is not None and ins.niveau_id not in niveau_ids_set:
            continue
        niv = niveau_map.get(ins.niveau_id)
        nom_niv = niv.nom if niv else f"Niveau {ins.niveau_id}"
        # Clé par identifiant : plusieurs niveaux peuvent porter le même nom
        # (ex. les trois « Cycle ingénieur 1 (L3) »), mais ont des délibérations
        # distinctes et doivent rester des lignes séparées.
        cle_niv = ins.niveau_id if ins.niveau_id else nom_niv
        agg = par_niveau.setdefault(cle_niv, {
            "niveau": nom_niv, "inscrits": set(), "admis": 0,
            "ajournes": 0, "niveau_id": ins.niveau_id,
        })
        agg["inscrits"].add(ins.etudiant_id)

        finales = [d for d in decisions_par_inscription.get(ins.id, []) if d not in NON_FINAL]
        if not finales:
            continue
        # Admis uniquement si tous les semestres délibérés sont validés.
        if all(d in ADMIS_DECISIONS for d in finales):
            agg["admis"] += 1
        else:
            agg["ajournes"] += 1
    lignes_resultats = []
    total_admis = 0
    total_ins = 0
    for agg in sorted(par_niveau.values(), key=lambda a: (a.get("niveau") or "", a.get("niveau_id") or 0)):
        nom = agg["niveau"]
        n_ins = len(agg["inscrits"])
        n_admis = agg["admis"]
        n_aj = agg["ajournes"]
        taux = round((n_admis / n_ins * 100), 1) if n_ins else 0.0
        lignes_resultats.append({
            "niveau": nom, "niveau_id": agg.get("niveau_id"),
            "inscrits": n_ins, "presents": n_ins, "admis": n_admis, "ajournes": n_aj, "taux": taux
        })
        total_admis += n_admis
        total_ins += n_ins
    taux_global = round((total_admis / total_ins * 100), 1) if total_ins else 0.0

    # exécution par niveau (heures affectées / effectuées) — source canonique
    # Lignes déjà calculées plus haut à partir d'une source de données unique.
    lignes_exec = []
    id_par_nom_niveau = {n.nom: n.id for n in niveaux_scope if n and n.nom and n.id}
    try:
        niveaux_exec = niveaux_scope if niveau_ids else niveaux
        for niv in niveaux_exec:
            if not niv or not niv.id:
                continue
            seen = set()
            p_val = 0.0
            r_val = 0.0
            for l in lignes_par_niveau.get(niv.id, []):
                ens = l.get("enseignant_id")
                for ec in (l.get("ecues") or []):
                    key = (ens, ec.get("code"), ec.get("nom"))
                    if key in seen:
                        continue
                    seen.add(key)
                    p_val += float(ec.get("planifiees") or 0)
                    r_val += float(ec.get("effectuees") or 0)
            p_val = round(p_val, 1)
            r_val = round(r_val, 1)
            if p_val == 0 and r_val == 0:
                continue
            taux = round((r_val / p_val * 100), 1) if p_val else 0.0
            lignes_exec.append({"niveau": niv.nom, "niveau_id": niv.id, "prevues": p_val, "realisees": r_val, "taux": taux})
    except Exception:
        par_niveau_exec = {}
        for s in prevues:
            niv_noms = []
            for g in (s.groupes or []):
                nid = groupe_niveau_id.get(g.id)
                if niveau_ids and nid not in set(niveau_ids):
                    continue
                nom_niv = groupe_niveau.get(g.id, "")
                if nom_niv:
                    niv_noms.append(nom_niv)
            if not niv_noms:
                continue
            niv_noms = sorted(set(niv_noms))
            duree = 0.0
            c = s.creneau
            if c and c.debut and c.fin:
                try:
                    fmt = "%H:%M"
                    d1 = datetime.strptime(c.debut, fmt); d2 = datetime.strptime(c.fin, fmt)
                    duree = max((d2 - d1).total_seconds() / 3600.0, 0.0)
                except Exception:
                    duree = 0.0
            for niv_nom in niv_noms:
                agg = par_niveau_exec.setdefault(niv_nom, {"prevues": 0.0, "realisees": 0.0})
                agg["prevues"] += duree
                if (s.statut or "").lower() == "effectuee":
                    agg["realisees"] += duree
        for nom, agg in sorted(par_niveau_exec.items()):
            p_val = round(agg["prevues"], 1); r_val = round(agg["realisees"], 1)
            taux = round((r_val / p_val * 100), 1) if p_val else 0.0
            lignes_exec.append({"niveau": nom, "niveau_id": id_par_nom_niveau.get(nom), "prevues": p_val, "realisees": r_val, "taux": taux})

    return {
        "nb_enseignants": nb_ens,
        "nb_permanents": nb_perm,
        "nb_vacataires": nb_vac,
        "nb_inscrits": nb_inscrits,
        "inscrits_par_niveau": inscrits_par_niveau,
        "formations": formations,
        "niveaux": niveaux_txt,
        "h_prevues": round(h_prevues, 1),
        "h_realisees": round(h_realisees, 1),
        "taux_exec": taux_exec,
        "par_type": par_type,
        "nb_evals": nb_evals,
        "calendrier_eval": calendrier_eval,
        "lignes_resultats": lignes_resultats,
        "taux_reussite_global": taux_global,
        "lignes_exec": lignes_exec,
        "niveaux_selectionnes": niveaux_selectionnes,
        "semestres": [s.nom for s in semestres],
        "semestres_selectionnes": [s.nom for s in semestres],
        "niveau_ids_selectionnes": niveau_ids,
    }


def _set_para_text(paragraph, value: str) -> None:
    # remplace le texte du paragraphe en conservant le style du premier run
    runs = paragraph.runs
    if not runs:
        paragraph.add_run(value)
        return
    runs[0].text = value
    for run in runs[1:]:
        run.text = ""


def _replace_in_paragraph_list(paragraphs, replacements: dict[str, str]) -> None:
    for p in paragraphs:
        full = "".join(r.text for r in p.runs)
        if not full:
            continue
        new = full
        for k, v in replacements.items():
            if k in new:
                new = new.replace(k, v)
        if new != full:
            # simple: put everything in first run
            if p.runs:
                p.runs[0].text = new
                for r in p.runs[1:]:
                    r.text = ""


def _replace_in_paragraphs(doc, replacements: dict[str, str]) -> None:
    _replace_in_paragraph_list(doc.paragraphs, replacements)


def _replace_in_cell_list(cells, replacements: dict[str, str]) -> None:
    for cell in cells:
        _replace_in_paragraph_list(cell.paragraphs, replacements)


def _replace_in_tables(tables, replacements: dict[str, str]) -> None:
    for table in tables:
        for row in table.rows:
            _replace_in_cell_list(row.cells, replacements)


def _replace_in_sections(doc, replacements: dict[str, str]) -> None:
    """Remplace les placeholders dans les en-têtes et pieds de page."""
    for section in doc.sections:
        for part in (section.header, section.footer):
            _replace_in_paragraph_list(part.paragraphs, replacements)
            _replace_in_tables(part.tables, replacements)


def _inserer_logo(doc, chemin: Path) -> None:
    """Remplace le placeholder [LOGO DE L'ÉTABLISSEMENT] par le logo CIAR."""
    if not chemin.exists():
        return
    cible = None
    for para in doc.paragraphs:
        if "LOGO DE L" in (para.text or "").upper():
            cible = para
            break
    if cible is None:
        return
    _set_para_text(cible, "")
    try:
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.shared import Cm

        cible.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cible.add_run().add_picture(str(chemin), width=Cm(4.5))
    except Exception:
        # ne pas bloquer la génération si l'image est illisible
        _set_para_text(cible, "")


def _set_cell(table, row_idx: int, col_idx: int, value: str) -> None:
    row = table.rows[row_idx]
    cell = row.cells[col_idx]
    # éviter duplication de cellules fusionnées: on cible le premier paragraphe
    p = cell.paragraphs[0] if cell.paragraphs else cell.add_paragraph()
    _set_para_text(p, value)
    for extra in cell.paragraphs[1:]:
        _set_para_text(extra, "")


def _clear_data_rows(table, keep_header_rows: int = 1) -> None:
    # supprime les lignes après l'en-tête
    tbl = table._tbl
    for row in table.rows[keep_header_rows:]:
        tr = row._tr
        tbl.remove(tr)


def _add_row(table, values: list[str]) -> None:
    row = table.add_row()
    for i, val in enumerate(values):
        if i < len(row.cells):
            cell = row.cells[i]
            p = cell.paragraphs[0] if cell.paragraphs else cell.add_paragraph()
            _set_para_text(p, str(val))
    return row


def _remplir_table_lignes(table, lignes: list[dict] | list[list[str]], colonnes: list[str], keep_header_rows: int = 1, min_rows: int = 0) -> None:
    _clear_data_rows(table, keep_header_rows=keep_header_rows)
    count = 0
    for ligne in lignes:
        if isinstance(ligne, dict):
            vals = [str(ligne.get(c, "")) for c in colonnes]
        else:
            vals = [str(v) for v in ligne]
        # skip completely empty rows
        if all(not v.strip() for v in vals):
            continue
        _add_row(table, vals)
        count += 1
    while count < min_rows:
        _add_row(table, ["" for _ in colonnes])
        count += 1


def _lignes_depuis_payload(lignes: list, nb_cols: int) -> list[list[str]]:
    out = []
    for item in lignes or []:
        if isinstance(item, dict) and "valeurs" in item:
            vals = [str(x) for x in (item.get("valeurs") or [])]
        elif isinstance(item, (list, tuple)):
            vals = [str(x) for x in item]
        else:
            continue
        vals = (vals + [""] * nb_cols)[:nb_cols]
        if any(v.strip() for v in vals):
            out.append(vals)
    return out


def _donnees_par_niveau_selectionne(stats: dict, cle_lignes: str) -> list[tuple[str, dict | None, int | None]]:
    """Retourne une ligne par niveau sélectionné, même sans donnée calculée."""
    selection = stats.get("niveaux_selectionnes") or []
    if not selection:
        return []
    lignes = stats.get(cle_lignes) or []
    par_id = {l.get("niveau_id"): l for l in lignes if l.get("niveau_id")}
    par_nom = {l.get("niveau"): l for l in lignes if l.get("niveau")}
    out = []
    for niv in selection:
        data = par_id.get(niv.get("id")) or par_nom.get(niv.get("nom_brut")) or par_nom.get(niv.get("nom"))
        out.append((niv.get("nom") or f"Niveau {niv.get('id')}", data, niv.get("id")))
    return out


def generer_rapport_docx(db: Session, payload: dict) -> tuple[BytesIO, str]:
    from docx import Document

    annee = str(payload.get("annee") or "").strip()
    semestre_filtre = str(payload.get("semestre_filtre") or payload.get("semestre") or "tous").strip() or "tous"
    niveau_ids = _normaliser_niveau_ids(payload.get("niveau_ids") or payload.get("niveaux_ids") or [])
    debut_stats = time.monotonic()
    stats = _calcul_stats(db, annee, semestre_filtre=semestre_filtre, niveau_ids=niveau_ids)
    logger.warning(
        "Rapport pedagogique: statistiques calculees en %.2fs (annee=%s, semestre=%s, niveaux=%s)",
        time.monotonic() - debut_stats,
        annee,
        semestre_filtre,
        niveau_ids,
    )
    p = _defaut_parametres()
    p.update(payload or {})

    structure = str(p.get("structure") or _nom_structure(db)).strip()
    etablissement = str(p.get("etablissement") or "CIAR-Mali").strip()
    responsable_nom = str(p.get("responsable_nom") or "[Nom et prénom]").strip()
    responsable_fonction = str(p.get("responsable_fonction") or "Responsable").strip()
    destinataire = str(p.get("destinataire") or "Direction / Conseil pédagogique").strip()
    periode_base = str(p.get("periode") or ("Année universitaire " + annee if annee else "[Période]")).strip()
    semestres_annee = _semestres_annee(db, annee) if annee else []
    semestres_selectionnes = _filtrer_semestres(semestres_annee, semestre_filtre)
    filtre_label = {
        "tous": "Tous les semestres",
        "impairs": "Semestres impairs (1,3,5,7,9)",
        "pairs": "Semestres pairs (2,4,6,8,10)",
    }.get(semestre_filtre.lower())
    if not filtre_label:
        if semestre_filtre.lower().startswith("semestre:"):
            raw = semestre_filtre.split(":", 1)[1].strip()
            sem_sel = None
            if raw.isdigit():
                sem_id = int(raw)
                sem_sel = next((s for s in semestres_annee if s.id == sem_id), None)
            if sem_sel is None:
                sem_sel = next(
                    (s for s in semestres_annee if (s.nom or "").strip().lower() == raw.lower()),
                    None,
                )
            filtre_label = (sem_sel.nom if sem_sel and sem_sel.nom else (f"Semestre {raw}" if raw else semestre_filtre))
        else:
            filtre_label = semestre_filtre
    niveaux_label = stats.get("niveaux") or "Tous les niveaux"
    if len(semestres_selectionnes) == 1:
        sem_nom = semestres_selectionnes[0].nom or filtre_label
        periode = f"{sem_nom} / Année universitaire {annee}" if annee else sem_nom
    else:
        periode = periode_base
        if filtre_label and filtre_label.lower() not in periode_base.lower():
            periode = f"{periode_base} — {filtre_label}"
    if niveau_ids and niveaux_label and niveaux_label not in periode:
        periode = f"{periode} — Niveaux: {niveaux_label}" 
    ville = str(p.get("ville_signature") or "Bamako").strip()
    date_soumission = datetime.now().strftime("%d/%m/%Y")
    date_longue = datetime.now().strftime("%d/%m/%Y")

    doc = Document(str(MODELE_RAPPORT))

    # Page de garde : [université] / [faculté] / [département] -> établissement + structure
    for para in doc.paragraphs:
        txt = para.text or ""
        haut = txt.upper()
        if "NOM DE L" in haut and "UNIVERSIT" in haut and ("FACULT" in haut or "PARTEMENT" in haut):
            _set_para_text(para, f"{etablissement}\n{structure}")
            break

    remplacements = {
        "[NOM DE L'UNIVERSITÉ / DE L'ÉTABLISSEMENT]": etablissement,
        "[NOM DE L’UNIVERSITÉ / DE L’ÉTABLISSEMENT]": etablissement,
        "[NOM DE L'UNIVERSITE / DE L'ETABLISSEMENT]": etablissement,
        "[NOM DE L’UNIVERSITE / DE L’ETABLISSEMENT]": etablissement,
        "[NOM DE L'ÉTABLISSEMENT]": etablissement,
        "[NOM DE L’ÉTABLISSEMENT]": etablissement,
        "[NOM DE L'ETABLISSEMENT]": etablissement,
        "[NOM DE L’ETABLISSEMENT]": etablissement,
        "[FACULTÉ / INSTITUT / CENTRE]": structure,
        "[FACULTE / INSTITUT / CENTRE]": structure,
        "[DÉPARTEMENT / FILIÈRE / SERVICE]": structure,
        "[DEPARTEMENT / FILIERE / SERVICE]": structure,
        "[DÉPARTEMENT / DIRECTION]": structure,
        "[DEPARTEMENT / DIRECTION]": structure,
        "[Semestre / Année universitaire / Période concernée]": f"{periode}" + (f" — {annee}" if annee and annee not in periode else ""),
        "[Semestre / Annee universitaire / Periode concernee]": f"{periode}" + (f" — {annee}" if annee and annee not in periode else ""),
        "[Année universitaire]": annee,
        "[Annee universitaire]": annee,
        "[Ville]": ville,
        "[Date]": date_longue,
        "[Nom et prénom]": responsable_nom,
        "[Nom et prenom]": responsable_nom,
        "[Fonction du responsable]": responsable_fonction,
    }
    _replace_in_paragraphs(doc, remplacements)
    _replace_in_tables(doc.tables, remplacements)
    _replace_in_sections(doc, remplacements)
    _inserer_logo(doc, LOGO_CIAR)

    def remplace_placeholder(prefixes: list[str], valeur: str):
        if not valeur or not valeur.strip():
            return
        for para in doc.paragraphs:
            txt = para.text.strip()
            for pref in prefixes:
                if txt.startswith(pref) or txt == pref:
                    _set_para_text(para, valeur.strip())
                    return

    remplace_placeholder(["[Présenter les trois à cinq faits", "[Présenter les trois"], str(p.get("faits_marquants") or ""))
    remplace_placeholder(["[Préciser les arbitrages", "[Preciser les arbitrages"], str(p.get("decisions_attendues") or ""))
    remplace_placeholder(["[Rappeler les missions", "[Rappeler les missions, les formations"], str(p.get("missions") or ""))
    remplace_placeholder(["[Présenter les filières", "[Presenter les filieres"], f"Formations : {stats['formations']}. Niveaux : {stats['niveaux']}.")
    remplace_placeholder(["[Pédagogie active", "[Pedagogie active"], str(p.get("innovations_pedagogiques") or ""))
    remplace_placeholder(["[Analyser les taux de réussite", "[Analyser les taux de reussite"], str(p.get("analyse_resultats") or ""))
    remplace_placeholder(["[Préciser les règles appliquées", "[Preciser les regles appliquees"], "Les règles de validation appliquées sont celles configurées dans le système (délibération/compensation selon les paramètres en vigueur).")
    remplace_placeholder(["[Tutorat, remédiation", "[Tutorat, remediation"], str(p.get("mesures_amelioration") or ""))
    remplace_placeholder(["[Structures d'accueil", "[Structures d’accueil"], str(p.get("suivi_stages") or ""))
    remplace_placeholder(["[Dispositifs de suivi", "[Dispositifs de suivi, constats"], str(p.get("assiduite") or ""))
    remplace_placeholder(["[Articles, communications", "[Articles, communications, ouvrages"], str(p.get("productions_scientifiques") or ""))
    remplace_placeholder(["[Projets, financements", "[Projets, financements, résultats valorisables"], str(p.get("projets_valorisation") or ""))
    remplace_placeholder(["[Universités, entreprises", "[Universites, entreprises"], str(p.get("partenaires") or ""))
    remplace_placeholder(["[Site web, communication", "[Site web, communication institutionnelle"], str(p.get("communication") or ""))
    remplace_placeholder(["[Faire ressortir le niveau global", "[Faire ressortir le niveau global de réalisation"], str(p.get("conclusion") or ""))

    tables = doc.tables
    if len(tables) > 0:
        t = tables[0]
        _set_cell(t, 1, 1, structure)
        _set_cell(t, 2, 1, f"{responsable_nom} — {responsable_fonction}" if responsable_nom != "[Nom et prénom]" else "[Nom, fonction et grade]")
        _set_cell(t, 3, 1, f"{periode}" + (f" ({annee})" if annee else ""))
        _set_cell(t, 4, 1, date_soumission)
        _set_cell(t, 5, 1, destinataire)

    if len(tables) > 1:
        t = tables[1]
        lignes = [
            ["Enseignements programmés (heures)", str(stats["h_prevues"]), str(stats["h_prevues"]), "Heures affectées (planifiées)"],
            ["Enseignements réalisés (heures)", str(stats["h_prevues"]), str(stats["h_realisees"]), f"{stats['taux_exec']} %"],
            ["Étudiants inscrits", str(stats["nb_inscrits"]), str(stats["nb_inscrits"]), annee or ""],
            ["Taux de réussite global", "-", f"{stats['taux_reussite_global']} %", "Basé sur les délibérations"],
            ["Évaluations enregistrées", "-", str(stats["nb_evals"]), "Évaluations dans le système"],
            ["Enseignants impliqués", "-", str(stats["nb_enseignants"]), f"Permanents: {stats['nb_permanents']} / Autres: {stats['nb_vacataires']}"],
            ["Activités institutionnelles", "[À renseigner]", "[À renseigner]", "Voir section paramétrée"],
        ]
        _remplir_table_lignes(t, lignes, ["i","c","r","o"], keep_header_rows=1)

    if len(tables) > 2:
        t = tables[2]
        _set_cell(t, 1, 1, periode + (f" ({annee})" if annee else ""))
        _set_cell(t, 2, 1, stats["formations"])
        _set_cell(t, 3, 1, stats["niveaux"])
        _set_cell(t, 4, 1, str(stats["nb_inscrits"]))
        _set_cell(t, 5, 1, f"{stats['nb_enseignants']} enseignants ({stats['nb_permanents']} permanents, {stats['nb_vacataires']} autres/vacataires)")

    if len(tables) > 3:
        obj = _lignes_depuis_payload(p.get("objectifs_assignes") or [], 4)
        if not obj:
            obj = [["[Objectif 1]", "[Livrable / indicateur]", "[Nom]", "[Date]"]]
        _remplir_table_lignes(tables[3], obj, ["o","r","res","e"], keep_header_rows=1, min_rows=1)

    if len(tables) > 4:
        lignes = []
        selection_exec = _donnees_par_niveau_selectionne(stats, "lignes_exec")
        if selection_exec:
            for libelle, l, _niv_id in selection_exec:
                if l:
                    lignes.append([libelle, "Tous ECUE (global)", str(l["prevues"]), str(l["realisees"]), f"{l['taux']} %", "Heures affectées / effectuées"])
                else:
                    lignes.append([libelle, "Tous ECUE (global)", "0", "0", "—", "Aucune heure affectée pour ce niveau"])
        else:
            for l in stats["lignes_exec"]:
                lignes.append([l["niveau"], "Tous ECUE (global)", str(l["prevues"]), str(l["realisees"]), f"{l['taux']} %", "Heures affectées / effectuées"])
        if not lignes:
            lignes = [["[Niveau]", "[ECUE]", str(stats["h_prevues"]), str(stats["h_realisees"]), f"{stats['taux_exec']} %", "Aucune séance trouvée pour la période"]]
        _remplir_table_lignes(tables[4], lignes, ["n","u","p","r","t","o"], keep_header_rows=1)

    if len(tables) > 5:
        pt = stats["par_type"]
        lignes = []
        mapping = [("Cours magistraux (CM)", "CM"), ("Travaux dirigés (TD)", "TD"), ("Travaux pratiques (TP)", "TP")]
        for lib, code in mapping:
            d = pt.get(code, {"prevues":0,"realisees":0})
            pv = d["prevues"]; rv = d["realisees"]
            ec = round(rv - pv, 1)
            lignes.append([lib, str(pv), str(rv), str(ec)])
        autres_p = round(max(stats["h_prevues"] - sum(pt.get(k,{}).get("prevues",0) for k in ["CM","TD","TP"]), 0), 1)
        autres_r = round(max(stats["h_realisees"] - sum(pt.get(k,{}).get("realisees",0) for k in ["CM","TD","TP"]), 0), 1)
        lignes.append(["Autres (examen/devoir/autre)", str(autres_p), str(autres_r), str(round(autres_r-autres_p,1))])
        _remplir_table_lignes(tables[5], lignes, ["t","p","r","e"], keep_header_rows=1)

    if len(tables) > 6:
        t = tables[6]
        cal = stats.get("calendrier_eval") or {}
        mapping = [(1, "cc"), (2, "examen"), (3, "rattrapage"), (4, "soutenance")]
        for row, key in mapping:
            prevue, effective, obs = cal.get(key, ("—", "—", "Aucune surveillance enregistrée"))
            _set_cell(t, row, 1, prevue)
            _set_cell(t, row, 2, effective)
            _set_cell(t, row, 3, obs)

    if len(tables) > 7:
        lignes = []
        selection_resultats = _donnees_par_niveau_selectionne(stats, "lignes_resultats")
        if selection_resultats:
            for libelle, l, niv_id in selection_resultats:
                if l:
                    lignes.append([libelle, str(l["inscrits"]), str(l["presents"]), str(l["admis"]), str(l["ajournes"]), f"{l['taux']} %"])
                else:
                    nb = (stats.get("inscrits_par_niveau") or {}).get(niv_id, 0)
                    lignes.append([libelle, str(nb), str(nb), "0", "0", "—"])
        else:
            for l in stats["lignes_resultats"]:
                lignes.append([l["niveau"], str(l["inscrits"]), str(l["presents"]), str(l["admis"]), str(l["ajournes"]), f"{l['taux']} %"])
        if not lignes:
            lignes = [["[Aucun résultat]", "0", "0", "0", "0", "0 %"]]
        _remplir_table_lignes(tables[7], lignes, ["n","i","p","a","aj","t"], keep_header_rows=1)

    if len(tables) > 8:
        section = p.get("encadrement") or {}
        lignes = _lignes_depuis_payload(section.get("lignes") if isinstance(section, dict) else [], 5)
        if not lignes:
            lignes = [["Encadrement / suivi", "[Public]", "[Effectif]", "[Responsable]", "[À renseigner]"]]
        _remplir_table_lignes(tables[8], lignes, ["a","pu","e","r","o"], keep_header_rows=1)

    if len(tables) > 9:
        section = p.get("recherche") or {}
        lignes = _lignes_depuis_payload(section.get("lignes") if isinstance(section, dict) else [], 5)
        if not lignes:
            lignes = [["[Type]", "[Intitulé]", "[Participants]", "[Date]", "[À renseigner]"]]
        _remplir_table_lignes(tables[9], lignes, ["t","i","p","d","r"], keep_header_rows=1)

    if len(tables) > 10:
        section = p.get("institutionnel") or {}
        lignes = _lignes_depuis_payload(section.get("lignes") if isinstance(section, dict) else [], 5)
        if not lignes:
            lignes = [["[Activité]", "[Rôle]", "[Date]", "[Participants]", "[À renseigner]"]]
        _remplir_table_lignes(tables[10], lignes, ["a","ro","d","p","r"], keep_header_rows=1)

    if len(tables) > 11:
        section = p.get("ressources_humaines") or {}
        lignes = _lignes_depuis_payload(section.get("lignes") if isinstance(section, dict) else [], 4)
        if not lignes:
            lignes = [
                ["Enseignants permanents", str(stats["nb_permanents"]), "[À renseigner]", ""],
                ["Enseignants vacataires / autres", str(stats["nb_vacataires"]), "[À renseigner]", ""],
                ["Personnel administratif", "[À renseigner]", "[À renseigner]", ""],
                ["Personnel technique", "[À renseigner]", "[À renseigner]", ""],
            ]
        _remplir_table_lignes(tables[11], lignes, ["c","d","b","o"], keep_header_rows=1)

    if len(tables) > 12:
        section = p.get("infrastructures") or {}
        lignes = _lignes_depuis_payload(section.get("lignes") if isinstance(section, dict) else [], 4)
        if not lignes:
            lignes = [["Salles de cours", "[À renseigner]", "[À renseigner]", "[À renseigner]"]]
        _remplir_table_lignes(tables[12], lignes, ["r","e","b","a"], keep_header_rows=1)

    if len(tables) > 13:
        section = p.get("budget") or {}
        lignes = _lignes_depuis_payload(section.get("lignes") if isinstance(section, dict) else [], 5)
        if not lignes:
            lignes = [["[Rubrique]", "[À renseigner]", "[À renseigner]", "[À renseigner]", "[À renseigner]"]]
        _remplir_table_lignes(tables[13], lignes, ["r","p","e","pa","ec"], keep_header_rows=1)

    if len(tables) > 14:
        lignes = _lignes_depuis_payload(p.get("difficultes") or [], 6)
        if not lignes:
            lignes = [["[Difficulté]", "[Conséquence]", "[Priorité]", "[Mesure corrective]", "[Responsable]", "[Échéance]"]]
        _remplir_table_lignes(tables[14], lignes, ["d","c","p","m","r","e"], keep_header_rows=1)

    if len(tables) > 15:
        lignes = [
            ["Taux d'exécution des enseignements", "100 %", "100 %", f"{stats['taux_exec']} %", "Atteint" if stats['taux_exec'] >= 90 else ("Partiel" if stats['taux_exec'] > 0 else "Non renseigné"), "Heures réalisées / heures planifiées"],
            ["Taux de réussite global", "-", "-", f"{stats['taux_reussite_global']} %", "Partiel" if stats['taux_reussite_global'] > 0 else "Non renseigné", "Basé sur les délibérations"],
            ["Évaluations enregistrées", "-", "-", str(stats["nb_evals"]), "Atteint" if stats["nb_evals"] > 0 else "Non renseigné", "Nombre d'évaluations saisies"],
            ["Étudiants inscrits", "-", "-", str(stats["nb_inscrits"]), "Renseigné" if stats["nb_inscrits"] > 0 else "Non renseigné", "Inscriptions année " + (annee or "")],
        ]
        _remplir_table_lignes(tables[15], lignes, ["o","ref","c","r","e","co"], keep_header_rows=1)

    if len(tables) > 16:
        lignes = _lignes_depuis_payload(p.get("plan_action") or [], 6)
        if not lignes:
            lignes = [["[Action 1]", "[Livrable]", "[Indicateur]", "[Nom]", "[Moyens]", "[Date]"]]
        _remplir_table_lignes(tables[16], lignes, ["a","l","i","r","m","e"], keep_header_rows=1)

    recos = [str(x).strip() for x in (p.get("recommandations") or []) if str(x).strip()]
    if recos:
        indices = [i for i, para in enumerate(doc.paragraphs) if para.text.strip().startswith("[Recommandation")]
        for idx, reco in zip(indices, recos):
            _set_para_text(doc.paragraphs[idx], reco)
        for idx in indices[len(recos):]:
            _set_para_text(doc.paragraphs[idx], "")

    priorites = [
        ("Priorité pédagogique", p.get("priorites_pedagogique")),
        ("Priorité scientifique", p.get("priorites_scientifique")),
        ("Priorité en ressources humaines et équipements", p.get("priorites_rh")),
        ("Priorité partenariale et institutionnelle", p.get("priorites_partenariale")),
    ]
    for label, valeur in priorites:
        if not valeur:
            continue
        for para in doc.paragraphs:
            if para.text.strip().startswith(label + " :"):
                _set_para_text(para, f"{label} : {valeur}")
                break

    tampon = BytesIO()
    doc.save(tampon)
    tampon.seek(0)
    nom = f"rapport_pedagogique_{annee.replace('/','-') if annee else 'periode'}.docx"
    return tampon, nom


@router.get("/rapport-pedagogique/parametres")
def lire_parametres_rapport(
    annee: str = "",
    semestre: str = "tous",
    niveaux: str | None = None,
    db: Session = Depends(get_db),
    _: object = Depends(admin_ou_gestionnaire),
):
    annees = _annees_disponibles(db)
    annee_demandee = (annee or "").strip()
    annee_eff = annee_demandee or _annee_courante(annees)
    payload = _charger_parametres(db, annee_eff)
    payload["annees_disponibles"] = annees
    payload["annee"] = annee_eff or str(payload.get("annee") or "")
    payload["structure_suggeree"] = _nom_structure(db)
    semestres_annee = _semestres_annee(db, annee_eff) if annee_eff else []
    semestres_selectionnes = _filtrer_semestres(semestres_annee, semestre or "tous")
    semestres_selectionnes_ids = [s.id for s in semestres_selectionnes if s.id]
    payload["semestres_disponibles"] = [{"id": s.id, "nom": s.nom, "numero": _numero_semestre(s)} for s in semestres_annee]

    niveaux_annee_ids: list[int] = []
    if annee_eff:
        niveaux_annee_ids = [
            int(nid)
            for (nid,) in (
                db.query(Inscription.niveau_id)
                .filter(Inscription.annee == annee_eff)
                .distinct()
                .all()
            )
            if nid
        ]

    # Niveaux proposés : restreints au semestre sélectionné quand un filtre
    # semestre est actif, sinon tous les niveaux de l'année.
    niveaux_semestre_ids: list[int] = []
    if semestres_selectionnes_ids and (semestre or "tous").strip().lower() not in ("", "tous", "all"):
        ids = set()
        ues_sem = db.query(UE).filter(UE.semestre_id.in_(semestres_selectionnes_ids)).all()
        for ue in ues_sem:
            if ue.niveau_id:
                ids.add(ue.niveau_id)
            for n in (ue.niveaux or []):
                if n.id:
                    ids.add(n.id)
        # Complément : niveaux présents via séances/groupes du semestre.
        if not ids:
            for s in db.query(Seance).filter(Seance.semestre_id.in_(semestres_selectionnes_ids)).all():
                for g in (s.groupes or []):
                    if g.niveau_id:
                        ids.add(g.niveau_id)
        # Complément : niveaux ayant des résultats de délibération dans ce semestre.
        if not ids:
            rs = (
                db.query(Inscription.niveau_id)
                .join(ResultatSemestre, ResultatSemestre.inscription_id == Inscription.id)
                .filter(ResultatSemestre.semestre_id.in_(semestres_selectionnes_ids))
            )
            if annee_eff:
                rs = rs.filter(Inscription.annee == annee_eff)
            ids.update(int(nid) for (nid,) in rs.distinct().all() if nid)
        niveaux_semestre_ids = [i for i in ids if i]

    niveaux_scope_ids = niveaux_semestre_ids or niveaux_annee_ids
    niveaux_q = db.query(Niveau)
    if niveaux_scope_ids:
        niveaux_q = niveaux_q.filter(Niveau.id.in_(niveaux_scope_ids))
    niveaux_all = niveaux_q.order_by(Niveau.nom.asc()).all()
    if not niveaux_all:
        niveaux_all = db.query(Niveau).order_by(Niveau.nom.asc()).all()
        niveaux_scope_ids = [n.id for n in niveaux_all]
    payload["niveaux_disponibles"] = [{"id": n.id, "nom": n.nom} for n in niveaux_all]
    disponibles_ids = {n.id for n in niveaux_all}

    if niveaux is None:
        # Défaut : tous les niveaux disponibles pour le filtre courant.
        niveau_ids = [nid for nid in niveaux_scope_ids if nid in disponibles_ids]
        if not niveau_ids:
            niveau_ids = [n.id for n in niveaux_all]
    else:
        niveau_ids = [nid for nid in _normaliser_niveau_ids([x for x in niveaux.split(",") if x.strip()]) if nid in disponibles_ids]
    payload["semestre_filtre"] = semestre or "tous"
    payload["niveau_ids"] = niveau_ids
    # Aperçu du tableau de bord : mêmes sources que le DOCX pour rester cohérent
    # avec le rapport généré (heures, délibérations, évaluations...).
    try:
        apercu = _calcul_stats(db, annee_eff, semestre or "tous", niveau_ids)
        payload["apercu_stats"] = {
            "nb_enseignants": apercu["nb_enseignants"],
            "nb_inscrits": apercu["nb_inscrits"],
            "h_prevues": apercu["h_prevues"],
            "h_realisees": apercu["h_realisees"],
            "taux_exec": apercu["taux_exec"],
            "taux_reussite_global": apercu["taux_reussite_global"],
            "nb_evals": apercu["nb_evals"],
        }
    except Exception:
        payload["apercu_stats"] = {}
    return payload


@router.put("/rapport-pedagogique/parametres")
def enregistrer_parametres_rapport(
    payload: dict,
    annee: str = "",
    db: Session = Depends(get_db),
    _: object = Depends(admin_ou_gestionnaire),
):
    annee_effective = annee or str(payload.get("annee") or "")
    _sauver_parametres(db, payload, annee_effective)
    return {"ok": True}


@router.post("/rapport-pedagogique/generer")
def generer_rapport_pedagogique(
    payload: dict,
    db: Session = Depends(get_db),
    _: object = Depends(admin_ou_gestionnaire),
):
    annee = str(payload.get("annee") or "")
    debut = time.monotonic()
    logger.warning(
        "Rapport pedagogique: requete recue (annee=%s, semestre=%s, niveaux=%s)",
        annee,
        payload.get("semestre_filtre") or "tous",
        payload.get("niveau_ids") or [],
    )
    # sauvegarde automatique des paramètres saisis
    try:
        _sauver_parametres(db, payload, annee)
    except Exception:
        logger.exception("Rapport pedagogique: echec sauvegarde parametres")
        db.rollback()
    apres_params = time.monotonic()
    logger.warning("Rapport pedagogique: parametres sauvés en %.2fs", apres_params - debut)
    try:
        tampon, nom = generer_rapport_docx(db, payload)
    except ModuleNotFoundError as exc:
        logger.exception(
            "Echec generation rapport pedagogique: dependance manquante (%s)",
            exc.name,
        )
        if (exc.name or "").startswith("docx"):
            raise HTTPException(
                status_code=500,
                detail=(
                    "python-docx n'est pas installe dans l'environnement Python local. "
                    "Lancez: pip install -r backend/requirements.txt"
                ),
            ) from exc
        raise
    except Exception:
        logger.exception(
            "Echec generation rapport pedagogique (annee=%s, %0.2fs)",
            annee,
            time.monotonic() - debut,
        )
        raise
    logger.warning(
        "Rapport pedagogique genere en %.2fs (parametres %.2fs + docx %.2fs) (annee=%s, semestre=%s, niveaux=%s)",
        time.monotonic() - debut,
        apres_params - debut,
        time.monotonic() - apres_params,
        annee,
        payload.get("semestre_filtre") or "tous",
        payload.get("niveau_ids") or [],
    )
    contenu = tampon.getvalue()
    tampon.close()
    return Response(
        content=contenu,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{nom}"'},
    )

