"""Agrégation des emplois du temps individuels des enseignants.

Une cellule du tableau est identifiée par (jour, créneau). Elle contient un ou
plusieurs ECUE, chacun avec son niveau/filière, ses groupes et le volume horaire
demandé :

* ``effectuees`` : durée des séances ``effectuee`` ;
* ``planifiees`` : nombre de séances programmées (hors ``annulee``) × 2 h.

Les séances de type « Devoir » ou « Examen » sont exclues de ces volumes, tout
en restant visibles dans le planning. Aucune table d'heures effectuées n'est
nécessaire : la source de vérité reste ``Seance.statut`` et ``Seance.creneau``.
"""
from collections import defaultdict
from datetime import date

from sqlalchemy.orm import Session, joinedload, selectinload

from .models import (
    Affectation,
    Creneau,
    Enseignant,
    Groupe,
    Niveau,
    Seance,
    heures_supplementaires_pour,
)
from .routers.heures import (
    annee_universitaire_courante,
    libelle_periode,
    semestres_numero,
    semestres_periode,
)
from .seances_utils import filtrer_seances_comptables

JOURS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi"]
HORAIRES_DEFAUT = [
    ("08:00", "10:00"),
    ("10:15", "12:15"),
    ("13:00", "15:00"),
    ("15:15", "17:15"),
]

TYPE_EFFECTUEES = "effectuees"
TYPE_PLANIFIEES = "planifiees"
TYPES_EDT = (TYPE_EFFECTUEES, TYPE_PLANIFIEES)
DUREE_SEANCE_PLANIFIEE = 2.0


def periode_valide(periode: str) -> bool:
    """« impairs », « pairs » ou un numéro de semestre de 1 à 10."""
    return (periode or "").strip().lower() in {
        "impairs",
        "pairs",
        *(str(numero) for numero in range(1, 11)),
    }


def normaliser_periode(periode: str, semestre_numero: int | None = None) -> str:
    """Le filtre numérique de l'interface envoie ``semestre_numero``."""
    if semestre_numero is not None:
        return str(int(semestre_numero))
    return (periode or "impairs").strip().lower()


def normaliser_type(type_emploi: str) -> str:
    valeur = (type_emploi or TYPE_EFFECTUEES).strip().lower()
    if valeur not in TYPES_EDT:
        raise ValueError(
            "Type d'emploi du temps invalide : choisissez « effectuees » ou « planifiees »."
        )
    return valeur


def libelle_type(type_emploi: str) -> str:
    if type_emploi == TYPE_PLANIFIEES:
        return "Heures planifiées (séances × 2 h)"
    return "Heures effectuées"


def _semestres_filtres(db: Session, annee: str | None, periode: str):
    """Semestres concernés, période normalisée et numéro éventuel."""
    valeur = (periode or "impairs").strip().lower()
    if not periode_valide(valeur):
        raise ValueError(
            "Période invalide : choisissez « impairs », « pairs » ou un semestre de 1 à 10."
        )
    if valeur in ("impairs", "pairs"):
        return semestres_periode(db, annee, valeur), valeur, None
    numero = int(valeur)
    return semestres_numero(db, annee, numero), valeur, numero


def _date_iso(valeur) -> str:
    if isinstance(valeur, date):
        return valeur.isoformat()
    return str(valeur or "")


def _date_francaise(valeur: date | None) -> str:
    """01/09/2026 : format court lisible dans un en-tête de document."""
    return valeur.strftime("%d/%m/%Y") if valeur else ""


def _dates_semestres(semestres: list) -> dict:
    """Bornes de la période affichée, pour les mentionner sur l'écran et le PDF."""
    debut = min(
        (semestre.date_debut for semestre in semestres if semestre.date_debut),
        default=None,
    )
    fin = max(
        (semestre.date_fin for semestre in semestres if semestre.date_fin),
        default=None,
    )
    libelle = ""
    if debut and fin:
        libelle = f"du {_date_francaise(debut)} au {_date_francaise(fin)}"
    elif debut:
        libelle = f"à partir du {_date_francaise(debut)}"
    elif fin:
        libelle = f"jusqu'au {_date_francaise(fin)}"
    return {
        "debut": _date_iso(debut),
        "fin": _date_iso(fin),
        "libelle": libelle,
    }


def identifiant_enseignant_connecte(utilisateur) -> int:
    """Identifiant de l'enseignant attaché au compte connecté."""
    identifiant = getattr(utilisateur, "enseignant_id", None)
    if identifiant is None:
        raise ValueError("Aucun profil enseignant n'est associé à ce compte.")
    return int(identifiant)


def _creneaux_sortie(creneaux: list[Creneau]) -> list[dict]:
    """Créneaux exposés à l'interface.

    Une base vierge ou héritée peut ne pas encore contenir de créneaux : on
    propose alors les horaires CIAR-Mali usuels pour que la grille reste
    lisible, sans rien écrire en base.
    """
    if creneaux:
        return [
            {
                "id": creneau.id,
                "jour": creneau.jour,
                "debut": creneau.debut,
                "fin": creneau.fin,
                "libelle": creneau.libelle or "",
            }
            for creneau in creneaux
        ]
    identifiant = 0
    resultat = []
    for jour in range(len(JOURS)):
        for debut, fin in HORAIRES_DEFAUT:
            identifiant += 1
            resultat.append(
                {"id": identifiant, "jour": jour, "debut": debut, "fin": fin, "libelle": ""}
            )
    return resultat


def _libelle_niveau(niveau: Niveau | None) -> str:
    if niveau is None:
        return ""
    code = (niveau.filiere.code if niveau.filiere else "").strip()
    nom = (niveau.nom or "").strip()
    if not nom:
        return ""
    return f"{nom} . {code}" if code else nom


def _contexte_seance(seance: Seance) -> tuple[str, str]:
    """« Niveau . Code Filière » et groupes associés à une séance."""
    niveaux: list[str] = []
    groupes: list[str] = []

    candidats = list(seance.groupes or [])
    affectation = seance.affectation
    if not candidats and affectation is not None and affectation.groupe is not None:
        candidats = [affectation.groupe]

    for groupe in candidats:
        libelle_niveau = _libelle_niveau(groupe.niveau)
        if libelle_niveau and libelle_niveau not in niveaux:
            niveaux.append(libelle_niveau)
        nom_groupe = (groupe.nom or "").strip()
        if nom_groupe and nom_groupe not in groupes:
            groupes.append(nom_groupe)

    if not niveaux and seance.ecue and seance.ecue.ue:
        ue = seance.ecue.ue
        for niveau in [ue.niveau, *(ue.niveaux or [])]:
            libelle_niveau = _libelle_niveau(niveau)
            if libelle_niveau and libelle_niveau not in niveaux:
                niveaux.append(libelle_niveau)

    return " · ".join(niveaux), " · ".join(groupes)


def rapport_edt_individuels(
    db: Session,
    annee: str | None = None,
    periode: str = "impairs",
    enseignant_id: int | None = None,
    type_emploi: str = TYPE_EFFECTUEES,
) -> dict:
    """Rapport complet : liste des enseignants et grille de chacun.

    ``enseignant_id`` limite la grille à un seul enseignant (vue détail et
    export individuel). Sans identifiant, tous les enseignants sont renvoyés,
    y compris ceux qui n'ont aucune séance sur la période.
    """
    type_emploi = normaliser_type(type_emploi)
    semestres, periode, numero = _semestres_filtres(db, annee, periode)
    annee_reponse = (
        annee
        or (semestres[0].annee if semestres else None)
        or annee_universitaire_courante()
    )

    creneaux_db = db.query(Creneau).order_by(Creneau.jour, Creneau.debut, Creneau.fin).all()
    creneaux = _creneaux_sortie(creneaux_db)
    creneaux_par_id = {creneau["id"]: creneau for creneau in creneaux}

    requete_enseignants = db.query(Enseignant)
    if enseignant_id is not None:
        requete_enseignants = requete_enseignants.filter(Enseignant.id == enseignant_id)
    enseignants = requete_enseignants.order_by(
        Enseignant.nom, Enseignant.prenom, Enseignant.matricule
    ).all()
    if enseignant_id is not None and not enseignants:
        raise ValueError("Enseignant introuvable")

    seances = []
    ids_semestres = [semestre.id for semestre in semestres]
    if ids_semestres:
        requete = (
            db.query(Seance)
            .options(
                joinedload(Seance.creneau),
                joinedload(Seance.ecue),
                joinedload(Seance.semestre),
                selectinload(Seance.groupes)
                .selectinload(Groupe.niveau)
                .selectinload(Niveau.filiere),
                selectinload(Seance.affectation)
                .selectinload(Affectation.groupe)
                .selectinload(Groupe.niveau)
                .selectinload(Niveau.filiere),
            )
            .filter(
                Seance.semestre_id.in_(ids_semestres),
                Seance.statut != "annulee",
            )
        )
        if enseignant_id is not None:
            requete = requete.filter(Seance.enseignant_id == enseignant_id)
        seances = filtrer_seances_comptables(requete.all())

    par_enseignant: dict[int, dict] = defaultdict(dict)
    totaux_effectues: dict[int, float] = defaultdict(float)
    totaux_planifies: dict[int, float] = defaultdict(float)
    comptes_effectues: dict[int, int] = defaultdict(int)
    comptes_planifies: dict[int, int] = defaultdict(int)

    for seance in seances:
        if seance.enseignant_id is None:
            continue
        duree_effectuee = float(seance.duree or 0) if seance.statut == "effectuee" else 0.0
        totaux_effectues[seance.enseignant_id] += duree_effectuee
        totaux_planifies[seance.enseignant_id] += DUREE_SEANCE_PLANIFIEE
        if seance.statut == "effectuee":
            comptes_effectues[seance.enseignant_id] += 1
        comptes_planifies[seance.enseignant_id] += 1

        creneau = seance.creneau
        if creneau is None:
            continue
        cellule = par_enseignant[seance.enseignant_id].setdefault(
            (creneau.jour or 0, creneau.id),
            {"lignes": {}},
        )
        ecue = seance.ecue
        code = (ecue.code if ecue else "").strip() or "ECUE ?"
        nom = (ecue.nom if ecue else "").strip()
        niveau, groupe = _contexte_seance(seance)
        ligne = cellule["lignes"].setdefault(
            (code, nom, niveau, groupe),
            {
                "code": code,
                "nom": nom,
                "niveau": niveau,
                "groupe": groupe,
                "heures_effectuees": 0.0,
                "heures_planifiees": 0.0,
                "seances": 0,
            },
        )
        ligne["heures_effectuees"] += duree_effectuee
        ligne["heures_planifiees"] += DUREE_SEANCE_PLANIFIEE
        ligne["seances"] += 1

    cle_heures = "heures_effectuees" if type_emploi == TYPE_EFFECTUEES else "heures_planifiees"
    cle_seances = "seances_effectuees" if type_emploi == TYPE_EFFECTUEES else "seances_planifiees"

    enseignants_sortie = []
    for enseignant in enseignants:
        cellules = []
        for (jour, creneau_id), cellule in sorted(
            par_enseignant.get(enseignant.id, {}).items(),
            key=lambda item: (
                item[0][0],
                creneaux_par_id.get(item[0][1], {}).get("debut", ""),
            ),
        ):
            creneau = creneaux_par_id.get(creneau_id)
            if creneau is None:
                continue
            lignes = []
            for ligne in sorted(
                cellule["lignes"].values(),
                key=lambda ligne: (
                    ligne["niveau"],
                    ligne["groupe"],
                    ligne["code"],
                    ligne["nom"],
                ),
            ):
                heures = round(ligne[cle_heures], 1)
                if heures <= 0:
                    continue
                lignes.append(
                    {
                        "code": ligne["code"],
                        "nom": ligne["nom"],
                        "niveau": ligne["niveau"],
                        "groupe": ligne["groupe"],
                        "heures": heures,
                        "heures_effectuees": round(ligne["heures_effectuees"], 1),
                        "heures_planifiees": round(ligne["heures_planifiees"], 1),
                        "seances": ligne["seances"],
                    }
                )
            if not lignes:
                continue
            cellules.append(
                {
                    "jour": jour,
                    "creneau_id": creneau_id,
                    "debut": creneau["debut"],
                    "fin": creneau["fin"],
                    "libelle": creneau["libelle"],
                    "lignes": lignes,
                    "heures": round(sum(l["heures"] for l in lignes), 1),
                }
            )
        heures_dues = enseignant.heures_dues
        heures_type = (
            totaux_effectues if type_emploi == TYPE_EFFECTUEES else totaux_planifies
        ).get(enseignant.id, 0.0)
        # Un vacataire cumule toutes les heures du type affiché ; un permanent
        # ne compte en heures supplémentaires que le dépassement de ses heures
        # effectuées au-delà de ses heures dues.
        heures_supplementaires = (
            heures_supplementaires_pour(enseignant.statut, heures_type, heures_dues)
            if not enseignant.est_permanent
            else heures_supplementaires_pour(
                enseignant.statut,
                totaux_effectues.get(enseignant.id, 0.0),
                heures_dues,
            )
        )
        enseignants_sortie.append(
            {
                "id": enseignant.id,
                "matricule": enseignant.matricule or "",
                "prenom": enseignant.prenom or "",
                "nom": enseignant.nom or "",
                "nom_complet": enseignant.nom_affichage,
                "date_naissance": _date_iso(enseignant.date_naissance),
                "lieu_naissance": enseignant.lieu_naissance or "",
                "statut": enseignant.statut,
                "heures_dues": heures_dues,
                "heures_supplementaires": heures_supplementaires,
                "heures": round(heures_type, 1),
                "heures_effectuees": round(totaux_effectues.get(enseignant.id, 0.0), 1),
                "heures_planifiees": round(totaux_planifies.get(enseignant.id, 0.0), 1),
                "seances": (
                    comptes_effectues if type_emploi == TYPE_EFFECTUEES else comptes_planifies
                ).get(enseignant.id, 0),
                "cellules": cellules,
            }
        )

    libelle = libelle_periode(
        annee_reponse,
        parite=periode if numero is None else None,
        numero=numero,
    )
    total_effectuees = round(sum(totaux_effectues.values()), 1)
    total_planifiees = round(sum(totaux_planifies.values()), 1)
    return {
        "annee": annee_reponse,
        "periode": periode,
        "numero": numero,
        "libelle": libelle,
        "type": type_emploi,
        "libelle_type": libelle_type(type_emploi),
        # Les heures supplémentaires ne sont calculées que sur une période
        # impairs/pairs, pas sur un numéro de semestre précis, et n'ont de sens
        # que sur le relevé des heures effectuées : sur « Heures planifiées »,
        # on n'affiche que le total planifié.
        "afficher_heures_supplementaires": (
            numero is None and type_emploi == TYPE_EFFECTUEES
        ),
        "dates": _dates_semestres(semestres),
        "semestres": [
            {
                "id": semestre.id,
                "nom": semestre.nom,
                "annee": semestre.annee,
                "date_debut": _date_iso(semestre.date_debut),
                "date_fin": _date_iso(semestre.date_fin),
            }
            for semestre in semestres
        ],
        "creneaux": creneaux,
        "enseignants": enseignants_sortie,
        "totaux": {
            "enseignants": len(enseignants_sortie),
            "heures": total_effectuees if type_emploi == TYPE_EFFECTUEES else total_planifiees,
            "heures_effectuees": total_effectuees,
            "heures_planifiees": total_planifiees,
            "heures_dues": round(
                sum(enseignant["heures_dues"] for enseignant in enseignants_sortie), 1
            ),
            "heures_supplementaires": round(
                sum(
                    enseignant["heures_supplementaires"]
                    for enseignant in enseignants_sortie
                ),
                1,
            ),
            cle_seances: sum(
                (comptes_effectues if type_emploi == TYPE_EFFECTUEES else comptes_planifies).values()
            ),
            "semestres": len(semestres),
        },
    }
