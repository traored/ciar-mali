"""Exports PDF et export CSV des heures."""
import csv
from datetime import datetime
from io import BytesIO, StringIO

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..edt_individuels import (
    identifiant_enseignant_connecte,
    normaliser_periode,
    rapport_edt_individuels,
)
from ..models import (
    Affectation,
    Creneau,
    ECUE,
    Enseignant,
    Filiere,
    Groupe,
    Niveau,
    Seance,
    Semestre,
    UE,
    Utilisateur,
)
from ..pdf_notes import generer_pdf_emargement_enseignants
from ..pdf_export import (
    generer_pdf_edt_individuels,
    generer_pdf_emploi,
    generer_pdf_heures,
    generer_pdf_liste_enseignants,
    generer_pdf_rapport_activites,
    generer_pdf_seances_enseignant,
)
from ..security import (
    admin_gestionnaire_superviseur,
    admin_ou_gestionnaire,
    enseignant_seul,
    utilisateur_courant,
)
from ..seances_utils import filtrer_seances_comptables

router = APIRouter(prefix="/api/export", tags=["exports"])


def _lignes_export_enseignants(db: Session) -> list[dict]:
    """Liste triée des enseignants, dans le même ordre que l'espace Ressources."""
    enseignants = (
        db.query(Enseignant)
        .options(joinedload(Enseignant.departement))
        .order_by(Enseignant.nom, Enseignant.prenom)
        .all()
    )
    return [
        {
            "matricule": e.matricule or "",
            "prenom": e.prenom or "",
            "nom": e.nom or "",
            "statut": e.statut or "",
            "grade": e.grade or "",
            "departement": e.departement.nom if e.departement else "",
            "email": e.email or "",
            "telephone": e.telephone or "",
        }
        for e in enseignants
    ]


@router.get("/enseignants.csv")
def export_enseignants_csv(
    db: Session = Depends(get_db),
    _: Utilisateur = Depends(admin_ou_gestionnaire),
):
    """Export CSV de la liste des enseignants (BOM UTF-8, séparateur ';')."""
    sortie = StringIO()
    sortie.write("\ufeff")
    writer = csv.writer(sortie, delimiter=";", lineterminator="\n")
    writer.writerow(
        ["Matricule", "Prénom", "Nom", "Statut", "Grade", "Département", "Email", "Tél."]
    )
    for ligne in _lignes_export_enseignants(db):
        writer.writerow(
            [
                ligne["matricule"],
                ligne["prenom"],
                ligne["nom"],
                ligne["statut"],
                ligne["grade"],
                ligne["departement"],
                ligne["email"],
                ligne["telephone"],
            ]
        )
    contenu = sortie.getvalue().encode("utf-8")
    nom = f"enseignants_{datetime.now().strftime('%Y-%m-%d')}.csv"
    return StreamingResponse(
        BytesIO(contenu),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nom}"'},
    )


@router.get("/enseignants.pdf")
def export_enseignants_pdf(
    db: Session = Depends(get_db),
    _: Utilisateur = Depends(admin_ou_gestionnaire),
):
    """Export PDF de la liste des enseignants."""
    tampon, nom = generer_pdf_liste_enseignants(_lignes_export_enseignants(db))
    return StreamingResponse(
        tampon,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nom}"'},
    )


def _lignes_export_seances_enseignant(
    db: Session, *, enseignant_id: int, annee: str
) -> tuple[Enseignant, list[dict]]:
    enseignant = db.get(Enseignant, enseignant_id)
    if not enseignant:
        raise HTTPException(404, "Enseignant introuvable")

    seances = (
        db.query(Seance)
        .join(Semestre, Semestre.id == Seance.semestre_id)
        .options(
            joinedload(Seance.creneau),
            joinedload(Seance.ecue).joinedload(ECUE.ue).joinedload(UE.niveau).joinedload(Niveau.filiere),
            joinedload(Seance.groupes).joinedload(Groupe.niveau).joinedload(Niveau.filiere),
        )
        .filter(Seance.enseignant_id == enseignant_id, Semestre.annee == annee)
        .all()
    )

    jours = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]

    def _cle(s: Seance):
        jour = s.creneau.jour if s.creneau and s.creneau.jour is not None else 99
        debut = s.creneau.debut if s.creneau else "99:99"
        groupe = (s.groupes[0].nom if s.groupes else "").lower()
        return (s.semaine or 0, jour, debut, groupe, (s.ecue.code if s.ecue else ""))

    seances.sort(key=_cle)

    lignes: list[dict] = []
    for s in seances:
        creneau = s.creneau
        jour_nom = jours[creneau.jour] if creneau and 0 <= (creneau.jour or 0) < len(jours) else ""
        horaire = ""
        if creneau:
            horaire = f"{(creneau.debut or '')[:5]}-{(creneau.fin or '')[:5]}".strip("-")
        creneau_libelle = " ".join(part for part in (jour_nom, horaire) if part).strip()

        groupes = list(s.groupes or [])
        groupes_noms = ", ".join(g.nom for g in groupes) if groupes else ""
        niveaux: list[str] = []
        filieres: list[str] = []
        vus_niveaux: set[int] = set()
        for g in groupes:
            n = g.niveau
            if n and n.id not in vus_niveaux:
                vus_niveaux.add(n.id)
                niveaux.append(n.nom or "")
                filieres.append(n.filiere.code if n.filiere else "")
        if not niveaux and s.ecue and s.ecue.ue and s.ecue.ue.niveau:
            n = s.ecue.ue.niveau
            niveaux.append(n.nom or "")
            filieres.append(n.filiere.code if n.filiere else "")

        lignes.append(
            {
                "matricule": enseignant.matricule or "",
                "prenom": enseignant.prenom or "",
                "nom": enseignant.nom or "",
                "ecue": f"{s.ecue.code} - {s.ecue.nom}" if s.ecue else "",
                "niveau": ", ".join(v for v in niveaux if v),
                "code_filiere": ", ".join(v for v in filieres if v),
                "groupe": groupes_noms,
                "semaine": s.semaine or 0,
                "creneau": creneau_libelle,
                "statut": (s.statut or "").strip(),
            }
        )
    return enseignant, lignes


@router.get("/seances-enseignant.pdf")
def export_seances_enseignant_pdf(
    enseignant_id: int = Query(..., ge=1),
    annee: str = Query(..., min_length=4),
    db: Session = Depends(get_db),
    _: Utilisateur = Depends(admin_ou_gestionnaire),
):
    """Export PDF de toutes les séances d'un enseignant pour une année universitaire."""
    enseignant, lignes = _lignes_export_seances_enseignant(
        db, enseignant_id=enseignant_id, annee=annee.strip()
    )
    tampon, nom = generer_pdf_seances_enseignant(
        enseignant=enseignant,
        annee=annee.strip(),
        lignes=lignes,
    )
    return StreamingResponse(
        tampon,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nom}"'},
    )


@router.get("/emploi-du-temps")
def export_emploi(
    type_cible: str = Query("groupe", alias="type"),
    cible_id: int | None = Query(None),
    semestre_id: int = Query(...),
    semaine: int = Query(1),
    db: Session = Depends(get_db),
    _: Utilisateur = Depends(utilisateur_courant),
):
    if type_cible != "global" and cible_id is None:
        raise HTTPException(422, "Le paramètre cible_id est requis pour ce type d'export")
    try:
        tampon, nom = generer_pdf_emploi(db, semestre_id, semaine, type_cible, cible_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc))
    return StreamingResponse(
        tampon,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nom}"'},
    )


@router.get("/emargement-enseignants")
def export_emargement_enseignants(
    semestre_id: list[int] = Query(..., description="Semestre(s) affiché(s) pour cette semaine"),
    semaine: int = Query(1, ge=1),
    semestre_reference: int | None = Query(
        None,
        description="Semestre de référence de la semaine civile (vue par parité)",
    ),
    filiere: str | None = Query(None, description="Filière sélectionnée dans l'écran"),
    niveau: str | None = Query(None, description="Niveau sélectionné dans l'écran"),
    type_cible: str = Query(
        "global", alias="type", description="Filtre actif de l'emploi du temps"
    ),
    cible_id: int | None = Query(None, description="Identifiant de la cible filtrée"),
    db: Session = Depends(get_db),
    _utilisateur=Depends(admin_gestionnaire_superviseur),
):
    """Liste des enseignants programmés sur la semaine.

    Les séances sont filtrées comme dans l'emploi du temps affiché. Réservé
    aux administrateurs, gestionnaires et superviseurs.
    """
    try:
        tampon, nom = generer_pdf_emargement_enseignants(
            db,
            semestre_id,
            semaine,
            semestre_reference,
            filiere,
            niveau,
            type_cible,
            cible_id,
        )
    except ValueError as exc:
        raise HTTPException(404, str(exc))
    return StreamingResponse(
        tampon,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nom}"'},
    )


@router.get("/emplois-du-temps-individuels")
def export_emplois_du_temps_individuels(
    annee: str | None = Query(None),
    periode: str = Query("impairs"),
    semestre_numero: int | None = Query(None, ge=1, le=10),
    type_emploi: str = Query("effectuees", alias="type"),
    enseignant_id: int | None = Query(None),
    db: Session = Depends(get_db),
    _utilisateur=Depends(admin_ou_gestionnaire),
):
    """Un seul PDF, une page par enseignant ; ``enseignant_id`` est facultatif."""
    try:
        rapport = rapport_edt_individuels(
            db,
            annee=annee,
            periode=normaliser_periode(periode, semestre_numero),
            enseignant_id=enseignant_id,
            type_emploi=type_emploi,
        )
    except ValueError as exc:
        code = 404 if "introuvable" in str(exc).lower() else 422
        raise HTTPException(code, str(exc))
    tampon, nom = generer_pdf_edt_individuels(rapport, db)
    return StreamingResponse(
        tampon,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nom}"'},
    )


@router.get("/emplois-du-temps-individuels/moi")
def export_mon_edt_individuel(
    annee: str | None = Query(None),
    periode: str = Query("impairs"),
    semestre_numero: int | None = Query(None, ge=1, le=10),
    type_emploi: str = Query("effectuees", alias="type"),
    utilisateur: Utilisateur = Depends(enseignant_seul),
    db: Session = Depends(get_db),
):
    """Un PDF à une page : l'emploi du temps de l'enseignant connecté."""
    try:
        identifiant = identifiant_enseignant_connecte(utilisateur)
        rapport = rapport_edt_individuels(
            db,
            annee=annee,
            periode=normaliser_periode(periode, semestre_numero),
            enseignant_id=identifiant,
            type_emploi=type_emploi,
        )
    except ValueError as exc:
        code = (
            404
            if "introuvable" in str(exc).lower() or "profil" in str(exc).lower()
            else 422
        )
        raise HTTPException(code, str(exc))
    tampon, nom = generer_pdf_edt_individuels(rapport, db)
    return StreamingResponse(
        tampon,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nom}"'},
    )


def _description_export_heures(
    donnees: dict,
    *,
    semestre_numero: int | None,
    parite: str | None,
    extension: str,
) -> tuple[str, str]:
    """Libellé et nom de fichier d'un export d'heures.

    Le libellé et le nom suivent la période réellement calculée par
    :func:`app.routers.heures.rapport_heures`, afin que le fichier exporté
    corresponde toujours aux volumes affichés à l'écran.
    """
    from ..routers.heures import libelle_periode

    periode = (parite or "").strip().lower()
    annee_cible = donnees.get("annee") or ""
    if semestre_numero is not None:
        return (
            libelle_periode(annee_cible, numero=semestre_numero),
            f"heures_enseignants_{annee_cible}_semestre_{semestre_numero}.{extension}",
        )
    if periode in ("impairs", "pairs"):
        return (
            libelle_periode(annee_cible, parite=periode),
            f"heures_enseignants_{annee_cible}_{periode}.{extension}",
        )
    semestre = donnees.get("semestre") or {}
    libelle = " · ".join(
        str(valeur) for valeur in (semestre.get("nom"), semestre.get("annee")) if valeur
    ) or "Heures enseignants"
    identifiant = semestre.get("id")
    nom = (
        f"heures_enseignants_{identifiant}.{extension}"
        if identifiant
        else f"heures_enseignants.{extension}"
    )
    return libelle, nom


def _rapport_heures_export(
    db: Session,
    utilisateur: Utilisateur,
    *,
    semestre_id: int | None,
    semestre_numero: int | None,
    annee: str | None,
    parite: str | None,
    niveau_id: int | None = None,
) -> dict:
    """Rapport d'heures calculé exactement comme la page « Heures »."""
    from ..routers.heures import rapport_heures

    return rapport_heures(
        semestre_id=semestre_id,
        semestre_numero=semestre_numero,
        enseignant_id=None,
        annee=annee,
        parite=parite,
        niveau_id=niveau_id,
        db=db,
        utilisateur=utilisateur,
    )


@router.get("/heures")
def export_heures(
    semestre_id: int | None = Query(None),
    semestre_numero: int | None = Query(None, ge=1, le=10),
    annee: str | None = Query(None),
    parite: str | None = Query(None),
    niveau_id: int | None = Query(None),
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(utilisateur_courant),
):
    donnees = _rapport_heures_export(
        db,
        utilisateur,
        semestre_id=semestre_id,
        semestre_numero=semestre_numero,
        annee=annee,
        parite=parite,
        niveau_id=niveau_id,
    )
    libelle, nom = _description_export_heures(
        donnees,
        semestre_numero=semestre_numero,
        parite=parite,
        extension="pdf",
    )
    tampon, nom = generer_pdf_heures(
        lignes=donnees["lignes"],
        libelle=libelle,
        nom_fichier=nom,
    )
    return StreamingResponse(
        tampon,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nom}"'},
    )


@router.get("/heures.csv")
def export_heures_csv(
    semestre_id: int | None = Query(None),
    semestre_numero: int | None = Query(None, ge=1, le=10),
    annee: str | None = Query(None),
    parite: str | None = Query(None),
    niveau_id: int | None = Query(None),
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(utilisateur_courant),
):
    donnees = _rapport_heures_export(
        db,
        utilisateur,
        semestre_id=semestre_id,
        semestre_numero=semestre_numero,
        annee=annee,
        parite=parite,
        niveau_id=niveau_id,
    )
    sortie = StringIO()
    sortie.write("\ufeff")
    writer = csv.writer(sortie, delimiter=";")
    writer.writerow(
        [
            "Prénom",
            "Nom",
            "Matricule",
            "Grade",
            "Département",
            "Heures dues",
            "Heures supplémentaires",
            "Heures planifiées",
            "Heures effectuées",
            "Reste à faire",
            "Taux (%)",
            "ECUE (cours effectués)",
        ]
    )
    for ligne in donnees["lignes"]:
        ecues_effectues = []
        vus = set()
        for ecue in (ligne.get("ecues") or []):
            if float(ecue.get("effectuees") or 0) <= 0:
                continue
            nom_ecue = str(ecue.get("nom") or ecue.get("code") or "").strip()
            if not nom_ecue or nom_ecue in vus:
                continue
            vus.add(nom_ecue)
            ecues_effectues.append(nom_ecue)
        writer.writerow(
            [
                ligne.get("prenom") or "",
                ligne.get("nom_famille") or ligne["nom"],
                ligne.get("matricule") or "",
                ligne.get("grade") or "",
                ligne["departement"],
                ligne["heures_dues"],
                str(ligne["heures_supplementaires"]).replace(".", ","),
                str(ligne["planifiees"]).replace(".", ","),
                str(ligne["effectuees"]).replace(".", ","),
                str(ligne["reste_a_faire"]).replace(".", ","),
                str(ligne["taux"]).replace(".", ","),
                ", ".join(ecues_effectues),
            ]
        )
    totaux = donnees.get("totaux") or {}
    if donnees["lignes"]:
        writer.writerow(
            [
                "Total",
                "",
                "",
                "",
                "",
                str(totaux.get("heures_dues", 0)).replace(".", ","),
                str(totaux.get("heures_supplementaires", 0)).replace(".", ","),
                str(totaux.get("planifiees", 0)).replace(".", ","),
                str(totaux.get("effectuees", 0)).replace(".", ","),
                str(totaux.get("reste_a_faire", 0)).replace(".", ","),
                str(totaux.get("taux", 0)).replace(".", ","),
                "",
            ]
        )
    contenu = sortie.getvalue().encode("utf-8")
    _, nom = _description_export_heures(
        donnees,
        semestre_numero=semestre_numero,
        parite=parite,
        extension="csv",
    )
    return StreamingResponse(
        BytesIO(contenu),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nom}"'},
    )


def _date_seance(seance, semestre):
    """Date approximative d'une séance (début semestre + semaine + jour)."""
    base = None
    if semestre and getattr(semestre, 'date_debut', None):
        base = semestre.date_debut
    if base is None:
        return None
    try:
        from datetime import timedelta
        jour = seance.creneau.jour if seance.creneau else 0
        return base + timedelta(days=max(0, (int(seance.semaine or 1) - 1) * 7 + int(jour)))
    except Exception:
        return None


@router.get("/rapport-activites")
def export_rapport_activites(
    semestre_id: int | None = Query(None),
    semestre_numero: int | None = Query(None, ge=1, le=10),
    annee: str | None = Query(None),
    parite: str | None = Query(None),
    niveau_id: int | None = Query(None),
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(utilisateur_courant),
):
    if utilisateur.role == "enseignant":
        from fastapi import HTTPException
        raise HTTPException(403, "Réservé à l'administration.")

    donnees = _rapport_heures_export(
        db,
        utilisateur,
        semestre_id=semestre_id,
        semestre_numero=semestre_numero,
        annee=annee,
        parite=parite,
    )
    libelle, _ = _description_export_heures(
        donnees,
        semestre_numero=semestre_numero,
        parite=parite,
        extension="pdf",
    )

    semestres_data = donnees.get("semestres") or []
    ids_semestres = [s.get("id") for s in semestres_data if s.get("id")]
    semestres_cibles = db.query(Semestre).filter(Semestre.id.in_(ids_semestres)).all() if ids_semestres else []
    semestres_par_id = {s.id: s for s in semestres_cibles}

    requete = db.query(Seance).filter(Seance.semestre_id.in_(ids_semestres)) if ids_semestres else db.query(Seance).filter(Seance.id == -1)
    seances = filtrer_seances_comptables(requete.all())
    if niveau_id is not None:
        seances = [s for s in seances if niveau_id in s.niveau_ids]

    seances_non_annulees = [s for s in seances if s.statut != "annulee"]
    enseignants_programmes = {s.enseignant_id for s in seances_non_annulees if s.enseignant_id}

    # Enseignants par niveau (libellé = niveau + code filière)
    def _lib_niveau(niv: Niveau | None) -> str | None:
        if not niv or not niv.nom:
            return None
        code = (getattr(niv, "filiere_code", "") or "").strip()
        return f"{niv.nom} ({code})" if code else niv.nom

    enseignants_par_niveau_map: dict[str, set[int]] = {}
    for s in seances_non_annulees:
        if not s.enseignant_id:
            continue
        niveaux: list[str] = []
        for g in (s.groupes or []):
            if niveau_id is not None and g.niveau_id != niveau_id:
                continue
            lib = _lib_niveau(g.niveau)
            if lib:
                niveaux.append(lib)
        if not niveaux:
            for nid in (s.niveau_ids or []):
                if niveau_id is not None and nid != niveau_id:
                    continue
                n = db.get(Niveau, nid)
                lib = _lib_niveau(n)
                if lib:
                    niveaux.append(lib)
        for lib_niv in set(niveaux):
            enseignants_par_niveau_map.setdefault(lib_niv, set()).add(s.enseignant_id)
    enseignants_par_niveau = [
        {"niveau": nom, "nombre": len(ids)}
        for nom, ids in sorted(enseignants_par_niveau_map.items())
    ]

    # ECUE avec enseignants affectés
    ues = db.query(UE).filter(UE.semestre_id.in_(ids_semestres)).all() if ids_semestres else []
    if niveau_id is not None:
        ues = [ue for ue in ues if niveau_id in ue.niveau_ids]
    ecue_ids = {ecue.id for ue in ues for ecue in ue.ecues}
    affectations = db.query(Affectation).filter(Affectation.semestre_id.in_(ids_semestres)).all() if ids_semestres else []
    affectations = [a for a in affectations if a.ecue_id in ecue_ids]
    aff_par_ecue: dict[int, list] = {}
    for a in affectations:
        aff_par_ecue.setdefault(a.ecue_id, []).append(a)

    ecues_affectees = []
    for ue in ues:
        for ecue in sorted(ue.ecues, key=lambda e: (e.code or '', e.nom or '')):
            affs = aff_par_ecue.get(ecue.id, [])
            noms = []
            vus = set()
            for a in affs:
                if a.enseignant and a.enseignant.id not in vus:
                    vus.add(a.enseignant.id)
                    noms.append(a.enseignant.nom_complet)
            if noms:
                ecues_affectees.append({
                    "code": ecue.code or "",
                    "nom": ecue.nom or "",
                    "enseignants": ", ".join(noms),
                    "nb_enseignants": len(noms),
                })

    # Progressions par ECUE
    prog_map: dict[tuple, dict] = {}
    for ligne in donnees.get("lignes", []):
        for ecue in (ligne.get("ecues") or []):
            cle = (ecue.get("code") or "", ecue.get("nom") or "")
            item = prog_map.setdefault(cle, {"code": cle[0], "nom": cle[1], "planifiees": 0.0, "effectuees": 0.0})
            item["planifiees"] += float(ecue.get("planifiees") or 0)
            item["effectuees"] += float(ecue.get("effectuees") or 0)
    progressions = []
    for item in prog_map.values():
        p = round(item["planifiees"], 1)
        e = round(item["effectuees"], 1)
        progressions.append({
            "code": item["code"], "nom": item["nom"],
            "planifiees": p, "effectuees": e,
            "taux": round((e / p * 100), 1) if p else 0.0,
        })
    # filtre défensif niveau : ne garder que les ECUE des UE du niveau sélectionné
    if niveau_id is not None:
        codes_ecue_niveau = { (ecue.code or "") for ue in ues for ecue in ue.ecues }
        progressions = [x for x in progressions if x["code"] in codes_ecue_niveau]
    progressions.sort(key=lambda x: (x["code"], x["nom"]))

    # Heures effectuées par mois
    mois_map: dict[str, float] = {}
    mois_ordre: dict[str, tuple] = {}
    mois_noms = ["", "Jan", "Fév", "Mar", "Avr", "Mai", "Juin", "Juil", "Août", "Sep", "Oct", "Nov", "Déc"]
    for s in seances:
        if s.statut != "effectuee":
            continue
        dt = _date_seance(s, semestres_par_id.get(s.semestre_id))
        if dt is None:
            continue
        cle = f"{dt.year}-{dt.month:02d}"
        mois_map[cle] = mois_map.get(cle, 0.0) + float(s.duree or 0)
        mois_ordre[cle] = (dt.year, dt.month)
    heures_par_mois = []
    for cle in sorted(mois_map.keys(), key=lambda k: mois_ordre.get(k, (0, 0))):
        y, m = mois_ordre[cle]
        heures_par_mois.append({"mois": f"{mois_noms[m]} {y}", "heures": round(mois_map[cle], 1)})

    lignes = donnees.get("lignes", [])
    # Source de vérité : somme des progressions ECUE affichées (cohérente avec le
    # tableau du PDF). Repli sur les totaux du rapport d'heures si aucune progression.
    if progressions:
        total_heures_affectees = round(sum(float(x.get("planifiees") or 0) for x in progressions), 1)
        total_heures_effectuees = round(sum(float(x.get("effectuees") or 0) for x in progressions), 1)
    else:
        total_heures_affectees = round(sum(float(l.get("planifiees") or 0) for l in lignes), 1)
        total_heures_effectuees = round(sum(float(l.get("effectuees") or 0) for l in lignes), 1)
    taux_realisation = round((total_heures_effectuees / total_heures_affectees * 100), 1) if total_heures_affectees else 0.0

    rapport = {
        "libelle": libelle,
        "total_enseignants_programmes": len(enseignants_programmes),
        "enseignants_par_niveau": enseignants_par_niveau,
        "ecues_affectees": ecues_affectees,
        "progressions": progressions,
        "heures_par_mois": heures_par_mois,
        "total_heures_affectees": total_heures_affectees,
        "total_heures_effectuees": total_heures_effectuees,
        "taux_realisation": taux_realisation,
    }
    tampon, nom = generer_pdf_rapport_activites(rapport)
    return StreamingResponse(
        tampon,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nom}"'},
    )
