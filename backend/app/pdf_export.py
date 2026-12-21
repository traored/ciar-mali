"""Exports PDF des emplois du temps et des heures enseignants."""
from datetime import datetime, timedelta
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.graphics.shapes import Drawing, String
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session

from .models import Creneau, Enseignant, Groupe, Niveau, Salle, Seance, Semestre
from .notes_service import LIEU_SIGNATURE_DEFAUT, libelle_signataire, lire_signataires

BLEU = colors.HexColor("#1e3a8a")
BLEU_CLAIR = colors.HexColor("#e0e7ff")
VERT_CLAIR = colors.HexColor("#dcfce7")
ORANGE_CLAIR = colors.HexColor("#ffedd5")
VIOLET_CLAIR = colors.HexColor("#ede9fe")
ROUGE_CLAIR = colors.HexColor("#fee2e2")
GRIS = colors.HexColor("#f1f5f9")
GRIS_BORD = colors.HexColor("#cbd5e1")
TYPES_COULEURS = {
    "CM": BLEU_CLAIR,
    "TD": VERT_CLAIR,
    "TP": ORANGE_CLAIR,
    "DEVOIR": VIOLET_CLAIR,
    "EXAMEN": ROUGE_CLAIR,
}
JOURS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi"]
MOIS_FR = [
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
]


def _styles():
    base = getSampleStyleSheet()
    return {
        "titre": ParagraphStyle(
            "titre", parent=base["Title"], fontSize=16, textColor=BLEU, spaceAfter=2, alignment=TA_CENTER
        ),
        "sous_titre": ParagraphStyle(
            "sous_titre", parent=base["Normal"], fontSize=10, textColor=colors.HexColor("#475569"),
            alignment=TA_CENTER, spaceAfter=8,
        ),
        "entete": ParagraphStyle(
            "entete", parent=base["Normal"], fontSize=8, textColor=colors.white,
            alignment=TA_CENTER, fontName="Helvetica-Bold",
        ),
        "horaire": ParagraphStyle(
            "horaire", parent=base["Normal"], fontSize=7.5, alignment=TA_CENTER, leading=9
        ),
        "cellule": ParagraphStyle("cellule", parent=base["Normal"], fontSize=6.8, leading=8.2),
        "cellule_compact": ParagraphStyle("cellule_compact", parent=base["Normal"], fontSize=5.8, leading=6.8),
        "vide": ParagraphStyle(
            "vide", parent=base["Normal"], fontSize=7, textColor=colors.HexColor("#94a3b8"),
            alignment=TA_CENTER,
        ),
        "signature_titre": ParagraphStyle(
            "signature_titre", parent=base["Normal"], fontSize=7.5,
            textColor=colors.HexColor("#475569"), alignment=TA_RIGHT, leading=9,
        ),
        "signature_nom": ParagraphStyle(
            "signature_nom", parent=base["Normal"], fontSize=9.5, fontName="Helvetica-Bold",
            textColor=colors.HexColor("#0f172a"), alignment=TA_RIGHT, leading=11,
        ),
        "signature_grade": ParagraphStyle(
            "signature_grade", parent=base["Normal"], fontSize=8,
            textColor=colors.HexColor("#334155"), alignment=TA_RIGHT, leading=9.5,
        ),
        "date_lieu": ParagraphStyle(
            "date_lieu", parent=base["Normal"], fontSize=8.5,
            textColor=colors.HexColor("#334155"), alignment=TA_RIGHT, leading=10,
        ),
        "signature_dept": ParagraphStyle(
            "signature_dept", parent=base["Normal"], fontSize=7.5,
            textColor=colors.HexColor("#475569"), alignment=TA_RIGHT, leading=9,
        ),
        "signature_enseignant_titre": ParagraphStyle(
            "signature_enseignant_titre", parent=base["Normal"], fontSize=7.5,
            textColor=colors.HexColor("#475569"), alignment=TA_LEFT, leading=9,
        ),
        "signature_enseignant_nom": ParagraphStyle(
            "signature_enseignant_nom", parent=base["Normal"], fontSize=9.5,
            fontName="Helvetica-Bold", textColor=colors.HexColor("#0f172a"),
            alignment=TA_LEFT, leading=11,
        ),
    }


def _pied_de_page(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.HexColor("#64748b"))
    canvas.drawString(1.2 * cm, 0.7 * cm, "CIAR-Mali · Gestion des emplois du temps universitaires")
    canvas.drawRightString(landscape(A4)[0] - 1.2 * cm, 0.7 * cm, f"Page {doc.page}")
    canvas.restoreState()


def _periode_semaine(semestre: Semestre, semaine: int) -> str:
    """Période du lundi au samedi correspondant à une semaine du semestre."""
    debut = semestre.date_debut + timedelta(days=(semaine - 1) * 7)
    fin = debut + timedelta(days=5)
    if debut.year == fin.year and debut.month == fin.month:
        return f"du {debut.day} au {fin.day} {MOIS_FR[fin.month - 1]} {fin.year}"
    if debut.year == fin.year:
        return (
            f"du {debut.day} {MOIS_FR[debut.month - 1]} au "
            f"{fin.day} {MOIS_FR[fin.month - 1]} {fin.year}"
        )
    return (
        f"du {debut.day} {MOIS_FR[debut.month - 1]} {debut.year} au "
        f"{fin.day} {MOIS_FR[fin.month - 1]} {fin.year}"
    )


def _departement_groupe(groupe: Groupe | None):
    """Département de rattachement d'un groupe (via sa filière)."""
    if groupe and groupe.niveau and groupe.niveau.filiere:
        return groupe.niveau.filiere.departement
    return None


def _departement_depuis_seances(seances: list[Seance]):
    """Département majoritaire des séances (utilisé pour l'export par salle)."""
    departements: dict[int, object] = {}
    compteurs: dict[int, int] = {}
    for seance in seances:
        departement = None
        if seance.ecue and seance.ecue.ue:
            departement = seance.ecue.ue.departement
        if departement is None and seance.enseignant:
            departement = seance.enseignant.departement
        if departement is not None:
            departements[departement.id] = departement
            compteurs[departement.id] = compteurs.get(departement.id, 0) + 1
    if not compteurs:
        return None
    return departements[max(compteurs, key=compteurs.get)]


def _ville_signature(signataires: dict | None) -> str:
    ville = (signataires or {}).get("ville") or LIEU_SIGNATURE_DEFAUT
    return str(ville).strip() or LIEU_SIGNATURE_DEFAUT


def _date_signature(styles, ville: str, largeur: float = 9 * cm):
    """Ligne « Fait à <ville>, le <date> » alignée à droite."""
    ligne = Table(
        [[Paragraph(f"Fait à {escape(ville)}, le {_date_longue_fr(datetime.now())}", styles["date_lieu"])]],
        colWidths=[largeur],
    )
    ligne.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))
    ligne.hAlign = "RIGHT"
    return ligne


def _bloc_signature(styles, signataire: dict | None, largeur: float = 8.5 * cm, espace: int = 26):
    """Bloc signature : même format que l'attestation de charges d'enseignement."""
    signataire = signataire or {}
    fonction = (signataire.get("fonction") or "").strip()
    nom = libelle_signataire(signataire)
    grade = (signataire.get("grade") or "").strip()
    lignes = [
        [Paragraph(escape(fonction) if fonction else "&nbsp;", styles["signature_titre"])],
        [Spacer(1, espace)],
        [Paragraph("&nbsp;", styles["signature_nom"])],
        [Paragraph(escape(nom) if nom else "&nbsp;", styles["signature_nom"])],
        [Paragraph(escape(grade) if grade else "&nbsp;", styles["signature_grade"])],
    ]
    tableau = Table(lignes, colWidths=[largeur])
    tableau.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
        ("LINEBELOW", (0, 2), (-1, 2), 0.7, colors.HexColor("#64748b")),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]))
    tableau.hAlign = "RIGHT"
    return tableau


def _texte_seance(seance: Seance, avec_groupes: bool = True) -> str:
    code = escape(seance.ecue.code if seance.ecue else "?")
    nom_ecue = escape(seance.ecue.nom) if seance.ecue and seance.ecue.nom else ""
    lignes = [f"<b>{code}" + (f" — {nom_ecue}" if nom_ecue else "") + "</b>"]
    type_seance = (seance.type_seance or "").upper()
    type_affiche = escape(type_seance)
    if type_seance in ("DEVOIR", "EXAMEN"):
        type_affiche = f'<font color="#dc2626"><b>{type_affiche}</b></font>'
    infos = [type_affiche]
    if seance.salle:
        infos.append(escape(seance.salle.nom))
    lignes.append(" · ".join(infos))
    if seance.enseignant:
        lignes.append(escape(seance.enseignant.nom_affichage))
    if avec_groupes and seance.groupes:
        lignes.append(escape(", ".join(g.nom for g in seance.groupes)))
    return "<br/>".join(lignes)


def _page_emploi(
    db: Session,
    semestre: Semestre,
    semaine: int,
    titre: str,
    seances: list[Seance],
    styles,
    departement=None,
    largeur_utile: float | None = None,
    hauteur_utile: float | None = None,
):
    creneaux = db.query(Creneau).order_by(Creneau.jour, Creneau.debut).all()
    horaires = sorted({(c.debut, c.fin) for c in creneaux})
    if not horaires:
        horaires = [("08:00", "10:00")]

    donnees = [
        [Paragraph("Horaire", styles["entete"])]
        + [Paragraph(jour, styles["entete"]) for jour in JOURS]
    ]
    styles_cellules = []
    for ligne_index, (debut, fin) in enumerate(horaires, start=1):
        ligne = [Paragraph(f"{debut}<br/>{fin}", styles["horaire"])]
        for jour_index, _jour in enumerate(JOURS):
            trouvees = [
                s
                for s in seances
                if s.creneau
                and s.creneau.jour == jour_index
                and s.creneau.debut == debut
            ]
            if trouvees:
                compact = len(trouvees) > 1
                separateur = "<br/>" if compact else "<br/><br/>"
                texte = separateur.join(_texte_seance(s) for s in trouvees)
                style_cellule = styles["cellule_compact"] if compact else styles["cellule"]
                ligne.append(Paragraph(texte, style_cellule))
                couleur = TYPES_COULEURS.get(trouvees[0].type_seance, GRIS)
                styles_cellules.append(("BACKGROUND", (jour_index + 1, ligne_index), (jour_index + 1, ligne_index), couleur))
            else:
                ligne.append(Paragraph("-", styles["vide"]))
        donnees.append(ligne)

    largeur = (landscape(A4)[0] - 2.4 * cm) / 7
    tableau = Table(donnees, colWidths=[2.2 * cm] + [largeur] * 6, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), BLEU),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, GRIS_BORD),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 1), (0, -1), GRIS),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("VALIGN", (0, 0), (0, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]
    style.extend(styles_cellules)
    tableau.setStyle(TableStyle(style))

    elements = [
        Paragraph(titre, styles["titre"]),
        Paragraph(
            f"{escape(semestre.nom)} — {escape(semestre.annee)} — Semaine {semaine} — "
            f"{_periode_semaine(semestre, semaine)}",
            styles["sous_titre"],
        ),
        tableau,
        Spacer(1, 6),
        Paragraph(
            "<b>Légende :</b> CM (bleu) · TD (vert) · TP (orange) · <font color='#dc2626'><b>Devoir</b></font> (violet) · <font color='#dc2626'><b>Examen</b></font> (rouge) — Document généré le "
            + datetime.now().strftime("%d/%m/%Y à %H:%M"),
            ParagraphStyle("legende", fontSize=7, textColor=colors.HexColor("#64748b")),
        ),
    ]
    signataires = lire_signataires(db)
    date_ligne = _date_signature(styles, _ville_signature(signataires))
    signature = _bloc_signature(styles, signataires.get("attestation"), largeur=9 * cm)
    bloc_signature = [date_ligne, Spacer(1, 2), signature]
    espace = 12.0
    if largeur_utile and hauteur_utile:
        utilisee = 0.0
        for element in elements:
            _, hauteur = element.wrap(largeur_utile, hauteur_utile)
            utilisee += hauteur + element.getSpaceBefore() + element.getSpaceAfter()
        hauteur_bloc = 0.0
        for element in bloc_signature:
            _, hauteur = element.wrap(largeur_utile, hauteur_utile)
            hauteur_bloc += hauteur + element.getSpaceBefore() + element.getSpaceAfter()
        espace = max(12.0, hauteur_utile - utilisee - hauteur_bloc - 4.0)
    elements.append(Spacer(1, espace))
    elements.append(KeepTogether(bloc_signature))
    return elements


def _cibles(db: Session, cible: str, cible_id: int | None):
    if cible == "global":
        groupes = (
            db.query(Groupe)
            .join(Niveau, Groupe.niveau_id == Niveau.id)
            .order_by(Niveau.nom, Groupe.nom)
            .all()
        )
        if not groupes:
            raise ValueError("Aucun groupe à exporter")
        return [
            (
                f"Emploi du temps — {g.nom} ({g.filiere_code} / {g.niveau_nom})",
                Seance.groupes.any(Groupe.id == g.id),
                True,
                _departement_groupe(g),
            )
            for g in groupes
        ]
    if cible_id is None:
        raise ValueError("Identifiant de la cible manquant")
    if cible == "groupe":
        groupe = db.get(Groupe, cible_id)
        if not groupe:
            raise ValueError("Groupe introuvable")
        titre = f"Emploi du temps — {groupe.nom} ({groupe.filiere_code} / {groupe.niveau_nom})"
        return [(titre, Seance.groupes.any(Groupe.id == groupe.id), True, _departement_groupe(groupe))]
    if cible == "enseignant":
        enseignant = db.get(Enseignant, cible_id)
        if not enseignant:
            raise ValueError("Enseignant introuvable")
        return [
            (
                f"Emploi du temps — {enseignant.nom_complet}",
                Seance.enseignant_id == cible_id,
                True,
                enseignant.departement,
            )
        ]
    if cible == "salle":
        salle = db.get(Salle, cible_id)
        if not salle:
            raise ValueError("Salle introuvable")
        return [(f"Emploi du temps — Salle {salle.nom}", Seance.salle_id == cible_id, True, None)]
    if cible == "niveau":
        niveau = db.get(Niveau, cible_id)
        if not niveau:
            raise ValueError("Niveau introuvable")
        departement = niveau.filiere.departement if niveau.filiere else None
        return [
            (
                f"Emploi du temps - {niveau.nom} ({niveau.filiere_code})",
                Seance.groupes.any(Groupe.niveau_id == cible_id),
                True,
                departement,
            )
        ]
    raise ValueError("Type d'export inconnu")


def generer_pdf_emploi(
    db: Session, semestre_id: int, semaine: int, cible: str, cible_id: int | None = None
) -> tuple[BytesIO, str]:
    semestre = db.get(Semestre, semestre_id)
    if not semestre:
        raise ValueError("Semestre introuvable")
    semaine = max(1, min(semaine, semestre.semaines))
    styles = _styles()
    cibles = _cibles(db, cible, cible_id)

    tampon = BytesIO()
    doc = SimpleDocTemplate(
        tampon,
        pagesize=landscape(A4),
        leftMargin=1.2 * cm,
        rightMargin=1.2 * cm,
        topMargin=1.0 * cm,
        bottomMargin=1.1 * cm,
        title="Emploi du temps",
    )
    elements = []
    for index, (titre, filtre, avec_groupes, departement) in enumerate(cibles):
        seances = (
            db.query(Seance)
            .filter(
                Seance.semestre_id == semestre.id,
                Seance.semaine == semaine,
                Seance.statut != "annulee",
            )
            .filter(filtre)
            .all()
        )
        if index:
            elements.append(PageBreak())
        elements.extend(
            _page_emploi(
                db,
                semestre,
                semaine,
                titre,
                seances,
                styles,
                departement,
                doc.width - 12,  # marges internes du cadre ReportLab
                doc.height - 12,
            )
        )

    doc.build(elements, onFirstPage=_pied_de_page, onLaterPages=_pied_de_page)
    tampon.seek(0)
    suffixe = cible if cible_id is None else f"{cible}_{cible_id}"
    nom = f"emploi_du_temps_{suffixe}_semaine_{semaine}.pdf"
    return tampon, nom


def generer_pdf_liste_enseignants(lignes: list[dict]) -> tuple[BytesIO, str]:
    """PDF de la liste des enseignants (Ressources -> Enseignants)."""
    styles = _styles()
    style_header = styles["entete"]
    style_cell = styles["cellule"]
    intitules = [
        "Matricule", "Prénom", "Nom", "Statut",
        "Grade", "Département", "Email", "Tél.",
    ]
    donnees: list[list] = [
        [Paragraph(escape(t), style_header) for t in intitules]
    ]
    for ligne in lignes:
        donnees.append(
            [
                Paragraph(escape(str(ligne.get(cle) or "")), style_cell)
                for cle in (
                    "matricule", "prenom", "nom", "statut",
                    "grade", "departement", "email", "telephone",
                )
            ]
        )
    if not lignes:
        donnees.append(
            [Paragraph("Aucun enseignant enregistré.", style_cell)] + [""] * 7
        )

    largeur_dispo = landscape(A4)[0] - 2.4 * cm
    poids = [1.2, 1.3, 1.3, 1.1, 1.1, 1.5, 2.0, 1.1]
    col_widths = [largeur_dispo * (p / sum(poids)) for p in poids]
    tableau = Table(donnees, colWidths=col_widths, repeatRows=1)
    tableau.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), BLEU),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, GRIS_BORD),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, GRIS]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )

    tampon = BytesIO()
    doc = SimpleDocTemplate(
        tampon,
        pagesize=landscape(A4),
        leftMargin=1.2 * cm,
        rightMargin=1.2 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.2 * cm,
        title="Liste des enseignants",
    )
    elements = [
        Paragraph("Liste des enseignants", styles["titre"]),
        Paragraph(
            f"Générée le {datetime.now().strftime('%d/%m/%Y')} · "
            f"{len(lignes)} enseignant(s)",
            styles["sous_titre"],
        ),
        Spacer(1, 6),
        tableau,
    ]
    doc.build(elements, onFirstPage=_pied_de_page, onLaterPages=_pied_de_page)
    tampon.seek(0)
    return tampon, f"enseignants_{datetime.now().strftime('%Y-%m-%d')}.pdf"


def generer_pdf_seances_enseignant(
    *, enseignant, annee: str, lignes: list[dict]
) -> tuple[BytesIO, str]:
    """PDF des séances d'un enseignant pour une année universitaire."""
    styles = _styles()
    style_header = styles["entete"]
    style_cell = styles["cellule"]

    intitules = [
        "Matricule",
        "Prénom",
        "Nom",
        "ECUE",
        "Niveau",
        "Code Filière",
        "Groupe",
        "Semaine",
        "Créneaux (jour et horaire)",
        "Statut Séance",
    ]
    cles = [
        "matricule",
        "prenom",
        "nom",
        "ecue",
        "niveau",
        "code_filiere",
        "groupe",
        "semaine",
        "creneau",
        "statut",
    ]
    donnees: list[list] = [
        [Paragraph(escape(t), style_header) for t in intitules]
    ]
    for ligne in lignes:
        ligne_pdf = []
        for cle in cles:
            valeur = ligne.get(cle, "")
            if cle == "semaine":
                valeur = str(valeur) if valeur else ""
            ligne_pdf.append(Paragraph(escape(str(valeur or "")), style_cell))
        donnees.append(ligne_pdf)

    if not lignes:
        donnees.append(
            [Paragraph("Aucune séance trouvée pour cette période.", style_cell)] + [""] * 9
        )

    largeur_dispo = landscape(A4)[0] - 2.4 * cm
    poids = [1.0, 1.1, 1.1, 2.2, 0.9, 0.9, 0.9, 0.6, 1.6, 0.9]
    col_widths = [largeur_dispo * (p / sum(poids)) for p in poids]
    tableau = Table(donnees, colWidths=col_widths, repeatRows=1)
    tableau.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), BLEU),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("GRID", (0, 0), (-1, -1), 0.5, GRIS_BORD),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, GRIS]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (7, 1), (7, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )

    nom_enseignant = (
        f"{getattr(enseignant, 'prenom', '')} {getattr(enseignant, 'nom', '')}".strip()
        or "enseignant"
    )
    matricule = getattr(enseignant, "matricule", "") or ""
    tampon = BytesIO()
    doc = SimpleDocTemplate(
        tampon,
        pagesize=landscape(A4),
        leftMargin=1.2 * cm,
        rightMargin=1.2 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.2 * cm,
        title=f"Séances {nom_enseignant} {annee}",
    )
    elements = [
        Paragraph("Séances par enseignant", styles["titre"]),
        Paragraph(
            f"Enseignant : {escape(nom_enseignant)}"
            + (f" ({escape(str(matricule))})" if matricule else "")
            + f" · Année universitaire : {escape(str(annee))} · {len(lignes)} séance(s)",
            styles["sous_titre"],
        ),
        Spacer(1, 6),
        tableau,
    ]
    doc.build(elements, onFirstPage=_pied_de_page, onLaterPages=_pied_de_page)
    tampon.seek(0)
    nom_fichier = (
        f"seances_{(getattr(enseignant, 'nom', '') or 'enseignant').strip().lower().replace(' ', '_')}_{annee}.pdf"
    )
    return tampon, nom_fichier


def generer_pdf_heures(
    *,
    lignes: list[dict],
    libelle: str,
    nom_fichier: str,
) -> tuple[BytesIO, str]:
    """PDF du suivi des heures à partir des lignes du rapport partagé.

    ``lignes`` provient de :func:`app.routers.heures.lignes_heures` : les
    volumes affichés sont donc identiques à ceux de l'API, du CSV et de la
    page Â« Heures enseignants Â».
    """
    tampon = BytesIO()
    doc = SimpleDocTemplate(
        tampon,
        pagesize=landscape(A4),
        leftMargin=1.2 * cm,
        rightMargin=1.2 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.2 * cm,
        title="Suivi des heures enseignants",
    )
    elements = [
        Paragraph("Suivi des heures enseignants", _styles()["titre"]),
        Paragraph(
            f"{escape(libelle)} — généré le {datetime.now().strftime('%d/%m/%Y')}",
            _styles()["sous_titre"],
        ),
        Spacer(1, 6),
    ]

    style_cell = ParagraphStyle(
        "cell_heures",
        parent=_styles()["cellule"],
        fontSize=7,
        leading=8.5,
    )
    style_ecue = ParagraphStyle(
        "ecue_heures",
        parent=_styles()["cellule"],
        fontSize=6.5,
        leading=7.8,
    )
    style_header = ParagraphStyle(
        "hdr_heures",
        parent=_styles()["cellule"],
        fontSize=7.5,
        leading=9,
        textColor=colors.white,
        fontName="Helvetica-Bold",
    )
    donnees = [
        [
            Paragraph("Prénom", style_header),
            Paragraph("Nom", style_header),
            Paragraph("Matricule", style_header),
            Paragraph("Grade", style_header),
            Paragraph("Département", style_header),
            Paragraph("Heures dues", style_header),
            Paragraph("Heures suppl.", style_header),
            Paragraph("Planifiées", style_header),
            Paragraph("Effectuées", style_header),
            Paragraph("Reste", style_header),
            Paragraph("Taux", style_header),
            Paragraph("ECUE (cours effectués)", style_header),
        ]
    ]
    total_planifiees = 0.0
    total_effectuees = 0.0
    total_heures_dues = 0.0
    total_supplementaires = 0.0
    for ligne in lignes:
        planifiees = float(ligne.get("planifiees") or 0)
        effectuees = float(ligne.get("effectuees") or 0)
        heures_dues = float(ligne.get("heures_dues") or 0)
        supplementaires = float(ligne.get("heures_supplementaires") or 0)
        total_planifiees += planifiees
        total_effectuees += effectuees
        total_heures_dues += heures_dues
        total_supplementaires += supplementaires
        ecues_effectues = []
        vus: set[str] = set()
        for ecue in (ligne.get("ecues") or []):
            if float(ecue.get("effectuees") or 0) <= 0:
                continue
            nom_ecue = str(ecue.get("nom") or ecue.get("code") or "").strip()
            if not nom_ecue or nom_ecue in vus:
                continue
            vus.add(nom_ecue)
            ecues_effectues.append(nom_ecue)
        donnees.append(
            [
                Paragraph(escape(str(ligne.get("prenom") or "")), style_cell),
                Paragraph(escape(str(ligne.get("nom_famille") or ligne.get("nom") or "")), style_cell),
                Paragraph(escape(str(ligne.get("matricule") or "")), style_cell),
                Paragraph(escape(str(ligne.get("grade") or "")), style_cell),
                Paragraph(escape(str(ligne.get("departement") or "")), style_cell),
                f"{heures_dues:g} h",
                f"{supplementaires:g} h",
                f"{planifiees:g} h",
                f"{effectuees:g} h",
                f"{max(0.0, planifiees - effectuees):g} h",
                f"{(effectuees / planifiees * 100) if planifiees else 0:.0f} %",
                Paragraph(escape(", ".join(ecues_effectues)) or "—", style_ecue),
            ]
        )

    if lignes:
        reste_total = max(0.0, total_planifiees - total_effectuees)
        donnees.append(
            [
                "Total",
                "",
                "",
                "",
                "",
                f"{total_heures_dues:g} h",
                f"{total_supplementaires:g} h",
                f"{total_planifiees:g} h",
                f"{total_effectuees:g} h",
                f"{reste_total:g} h",
                f"{(total_effectuees / total_planifiees * 100) if total_planifiees else 0:.0f} %",
                "",
            ]
        )

    largeur_dispo = landscape(A4)[0] - 2.4 * cm
    poids = [1.5, 1.8, 1.2, 2.0, 1.8, 1.0, 1.1, 1.0, 1.0, 0.9, 0.8, 5.4]
    colWidths = [largeur_dispo * (p / sum(poids)) for p in poids]
    tableau = Table(
        donnees,
        colWidths=colWidths,
        repeatRows=1,
    )
    tableau.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), BLEU),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, GRIS_BORD),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, GRIS]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    if lignes:
        tableau.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                    ("BACKGROUND", (0, -1), (-1, -1), BLEU_CLAIR),
                    ("LINEABOVE", (0, -1), (-1, -1), 1, BLEU),
                ]
            )
        )
    elements.append(tableau)
    elements.append(Spacer(1, 8))
    if lignes:
        note = (
            "Les heures planifiées correspondent aux volumes déclarés des "
            "affectations ; les heures effectuées aux séances marquées "
            "« effectuée ». Les séances de type Devoir ou Examen ne sont pas "
            "comptabilisées. Pour un vacataire, toutes les heures effectuées "
            "sont des heures supplémentaires ; pour un permanent, seul le "
            "dépassement de ses heures dues est compté."
        )
    else:
        note = "Aucune heure enregistrée pour cette période."
    elements.append(
        Paragraph(
            note,
            ParagraphStyle("note", fontSize=7.5, textColor=colors.HexColor("#64748b")),
        )
    )
    doc.build(elements, onFirstPage=_pied_de_page, onLaterPages=_pied_de_page)
    tampon.seek(0)
    return tampon, nom_fichier


def _heures_courtes_pdf(valeur) -> str:
    """12.0 â†’ Â« 12 Â», 12.5 â†’ Â« 12,5 Â» (format français des volumes)."""
    nombre = float(valeur or 0)
    if abs(nombre - round(nombre)) < 0.0001:
        return str(int(round(nombre)))
    return f"{nombre:.1f}".replace(".", ",")


def _date_longue_fr(valeur: datetime) -> str:
    """Â« 30 novembre 2026 Â» : même format que sur les relevés de notes."""
    return f"{valeur.day:02d} {MOIS_FR[valeur.month - 1]} {valeur.year}"


def _bloc_signature_edt(styles, signataires: dict, enseignant: dict):
    """Signature de l'enseignant à gauche, signataire des relevés à droite."""
    signataires = signataires or {}
    signataire = signataires.get("releve") or {}
    ville = str(signataires.get("ville") or LIEU_SIGNATURE_DEFAUT).strip() or LIEU_SIGNATURE_DEFAUT
    fonction = (signataire.get("fonction") or "").strip()
    nom_signataire = libelle_signataire(signataire)
    grade = (signataire.get("grade") or "").strip()

    nom_enseignant = str(enseignant.get("nom_complet") or "").strip() or "&nbsp;"
    matricule = str(enseignant.get("matricule") or "").strip()

    date_ligne = Table(
        [[Paragraph(f"Fait à {escape(ville)}, le {_date_longue_fr(datetime.now())}", styles["date_lieu"])]],
        colWidths=[9 * cm],
    )
    date_ligne.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    date_ligne.hAlign = "RIGHT"

    gauche = Table(
        [
            [Paragraph("Signature de l'enseignant", styles["signature_enseignant_titre"])],
            [Spacer(1, 0.55 * cm)],
            [Paragraph("&nbsp;", styles["signature_enseignant_nom"])],
            [Paragraph(escape(nom_enseignant), styles["signature_enseignant_nom"])],
            [
                Paragraph(
                    f"Matricule {escape(matricule)}" if matricule else "&nbsp;",
                    styles["signature_enseignant_titre"],
                )
            ],
        ],
        colWidths=[7.5 * cm],
    )
    droite = Table(
        [
            [Paragraph(escape(fonction) if fonction else "&nbsp;", styles["signature_titre"])],
            [Spacer(1, 0.55 * cm)],
            [Paragraph("&nbsp;", styles["signature_nom"])],
            [Paragraph(escape(nom_signataire) if nom_signataire else "&nbsp;", styles["signature_nom"])],
            [Paragraph(escape(grade) if grade else "&nbsp;", styles["signature_grade"])],
        ],
        colWidths=[9 * cm],
    )
    signature = Table([[gauche, droite]], colWidths=[7.5 * cm, 9 * cm])
    signature.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (0, 0), (0, 0), "LEFT"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return KeepTogether([date_ligne, Spacer(1, 2), signature])


TAILLES_CELLULE_EDT = (
    (8.2, 9.8, 4),
    (7.4, 8.8, 3),
    (6.8, 8.1, 2),
    (6.2, 7.5, 2),
    (5.8, 7.0, 1),
)


def _index_style_cellule(grille: list[list[str]]) -> int:
    """Police grande par défaut, réduite seulement pour les grilles denses."""
    lignes = 0
    maximum_cellule = 0
    for ligne in grille:
        for texte in ligne:
            if not texte:
                continue
            nombre = texte.count("<br/>") // 2 + 1
            lignes += nombre
            maximum_cellule = max(maximum_cellule, nombre)
    if lignes <= 34 and maximum_cellule <= 9:
        return 0
    if lignes <= 62 and maximum_cellule <= 14:
        return 1
    return 2


def generer_pdf_edt_individuels(rapport: dict, db: Session) -> tuple[BytesIO, str]:
    """Un seul PDF, une page par enseignant, avec la grille jour Ã— créneau.

    Les données proviennent de :func:`app.edt_individuels.rapport_edt_individuels`
    : les volumes affichés sont donc exactement ceux de l'API et de l'écran.
    """
    styles = _styles()
    entete_style = ParagraphStyle(
        "entete_edt_individuel",
        parent=styles["entete"],
        fontSize=8.5,
        leading=10,
    )
    horaire_style = ParagraphStyle(
        "horaire_edt_individuel",
        parent=styles["horaire"],
        fontSize=8,
        leading=10,
        fontName="Helvetica-Bold",
    )
    libelle_type = str(rapport.get("libelle_type") or "Heures effectuées")
    type_emploi = str(rapport.get("type") or "effectuees")
    suffixe_type = "effectuees" if type_emploi == "effectuees" else "planifiees"
    signataires = lire_signataires(db)
    creneaux = rapport.get("creneaux") or []
    horaires = sorted(
        {(str(c.get("debut", "")), str(c.get("fin", ""))) for c in creneaux}
    )
    if not horaires:
        horaires = [("08:00", "10:00"), ("10:15", "12:15"), ("13:00", "15:00"), ("15:15", "17:15")]
    index_horaire = {(debut, fin): index for index, (debut, fin) in enumerate(horaires)}
    index_creneau = {}
    for creneau in creneaux:
        cle = (str(creneau.get("debut", "")), str(creneau.get("fin", "")))
        if cle in index_horaire:
            index_creneau[int(creneau.get("id") or 0)] = index_horaire[cle]

    largeur_jour = (landscape(A4)[0] - 2.4 * cm - 2.2 * cm) / 6
    elements = []
    enseignants = rapport.get("enseignants") or []

    if not enseignants:
        elements.extend(
            [
                Paragraph("Emplois du temps individuels", styles["titre"]),
                Paragraph(
                    f"{escape(str(rapport.get('libelle') or ''))} — aucun enseignant enregistré.",
                    styles["sous_titre"],
                ),
            ]
        )
    for index_enseignant, enseignant in enumerate(enseignants):
        if index_enseignant:
            elements.append(PageBreak())

        nom = escape(str(enseignant.get("nom_complet") or ""))
        matricule = escape(str(enseignant.get("matricule") or "—"))
        date_naissance = escape(str(enseignant.get("date_naissance") or "—"))
        lieu_naissance = escape(str(enseignant.get("lieu_naissance") or "—"))
        total = _heures_courtes_pdf(enseignant.get("heures"))
        mot_total = "effectuées" if type_emploi == "effectuees" else "planifiées"
        dates_libelle = escape(str((rapport.get("dates") or {}).get("libelle") or ""))
        supplementaires = ""
        if rapport.get("afficher_heures_supplementaires"):
            heures_supp = _heures_courtes_pdf(enseignant.get("heures_supplementaires"))
            supplementaires = f" · Total Heures supplémentaires : {heures_supp} h"
        elements.append(
            Paragraph(f"Emploi du temps individuel — {nom}", styles["titre"])
        )
        elements.append(
            Paragraph(
                f"{escape(str(rapport.get('libelle') or ''))}"
                + (f" ({dates_libelle})" if dates_libelle else "")
                + f" · Matricule {matricule} · "
                f"Né(e) le {date_naissance} à {lieu_naissance} · Total {mot_total} : {total} h"
                + supplementaires,
                styles["sous_titre"],
            )
        )

        grille = [["" for _ in JOURS] for _ in horaires]
        for cellule in enseignant.get("cellules") or []:
            jour = int(cellule.get("jour") or 0)
            if jour < 0 or jour >= len(JOURS):
                continue
            ligne_index = index_creneau.get(int(cellule.get("creneau_id") or 0))
            if ligne_index is None:
                continue
            textes = []
            for ligne in cellule.get("lignes") or []:
                niveau = escape(str(ligne.get("niveau") or "").strip())
                groupe = escape(str(ligne.get("groupe") or "").strip())
                code = escape(str(ligne.get("code") or "").strip()) or "ECUE ?"
                intitule = escape(str(ligne.get("nom") or "").strip())
                heures = _heures_courtes_pdf(ligne.get("heures"))
                morceaux = [
                    f"<b>{code}</b>"
                    + (f" {intitule}" if intitule else "")
                    + f" ({heures}h)"
                ]
                if niveau:
                    morceaux.append(f"<b>{niveau}</b>")
                if groupe:
                    morceaux.append(groupe)
                textes.append("<br/>".join(morceaux))
            if textes:
                grille[ligne_index][jour] = "<br/><br/>".join(textes)

        largeur_tableau = 2.2 * cm + largeur_jour * 6
        hauteur_max_tableau = 320
        index_style = _index_style_cellule(grille)
        for index_candidat in range(index_style, len(TAILLES_CELLULE_EDT)):
            taille, interligne, padding_cellule = TAILLES_CELLULE_EDT[index_candidat]
            cellule_style = ParagraphStyle(
                "cellule_edt_individuel",
                parent=styles["cellule"],
                fontSize=taille,
                leading=interligne,
                alignment=TA_CENTER,
            )
            donnees = [
                [Paragraph("Créneau", entete_style)]
                + [Paragraph(jour, entete_style) for jour in JOURS]
            ]
            styles_cellules = []
            for ligne_index, (debut, fin) in enumerate(horaires, start=1):
                ligne = [Paragraph(f"{escape(debut)}<br/>{escape(fin)}", horaire_style)]
                for jour_index, texte in enumerate(grille[ligne_index - 1]):
                    if texte:
                        ligne.append(Paragraph(texte, cellule_style))
                        styles_cellules.append(
                            (
                                "BACKGROUND",
                                (jour_index + 1, ligne_index),
                                (jour_index + 1, ligne_index),
                                BLEU_CLAIR,
                            )
                        )
                    else:
                        ligne.append(Paragraph("—", styles["vide"]))
                donnees.append(ligne)

            tableau = Table(
                donnees,
                colWidths=[2.2 * cm] + [largeur_jour] * 6,
                repeatRows=1,
            )
            style = [
                ("BACKGROUND", (0, 0), (-1, 0), BLEU),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, GRIS_BORD),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 1), (0, -1), GRIS),
                ("ALIGN", (0, 0), (0, -1), "CENTER"),
                ("VALIGN", (0, 0), (0, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), padding_cellule),
                ("BOTTOMPADDING", (0, 0), (-1, -1), padding_cellule),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
            ]
            style.extend(styles_cellules)
            tableau.setStyle(TableStyle(style))
            if tableau.wrap(largeur_tableau, hauteur_max_tableau)[1] <= hauteur_max_tableau:
                break
        elements.append(tableau)
        elements.append(Spacer(1, 5))
        elements.append(
            Paragraph(
                f"Entre parenthèses : {escape(libelle_type.lower())} de l'ECUE dans ce créneau "
                "sur la période sélectionnée. Généré le "
                + datetime.now().strftime("%d/%m/%Y à %H:%M"),
                ParagraphStyle(
                    "note_edt_individuel",
                    fontSize=7.5,
                    textColor=colors.HexColor("#64748b"),
                ),
            )
        )
        elements.append(Spacer(1, 6))
        elements.append(_bloc_signature_edt(styles, signataires, enseignant))

    if not enseignants:
        elements.append(Spacer(1, 14))
        elements.append(_bloc_signature_edt(styles, signataires, {}))

    tampon = BytesIO()
    doc = SimpleDocTemplate(
        tampon,
        pagesize=landscape(A4),
        leftMargin=1.2 * cm,
        rightMargin=1.2 * cm,
        topMargin=1.0 * cm,
        bottomMargin=1.1 * cm,
        title="Emplois du temps individuels",
    )
    doc.build(elements, onFirstPage=_pied_de_page, onLaterPages=_pied_de_page)
    tampon.seek(0)
    annee = str(rapport.get("annee") or "").replace(" ", "") or "toutes"
    periode = str(rapport.get("periode") or "impairs")
    nom = f"emplois_du_temps_individuels_{annee}_{periode}_{suffixe_type}.pdf"
    return tampon, nom


def _tableau_simple(entetes: list[str], lignes: list[list], col_widths: list[float]) -> Table:
    data = [entetes] + lignes
    table = Table(data, colWidths=col_widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLEU),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, GRIS]),
        ("GRID", (0, 0), (-1, -1), 0.4, GRIS_BORD),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def generer_pdf_rapport_activites(rapport: dict) -> tuple[BytesIO, str]:
    """Rapport d'activités du tableau de bord (PDF)."""
    tampon = BytesIO()
    doc = SimpleDocTemplate(
        tampon,
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.4 * cm,
        bottomMargin=1.4 * cm,
        title="Rapport d'activités",
    )
    styles = _styles()
    styles_local = {
        "titre_section": ParagraphStyle("titre_section", parent=styles["sous_titre"], fontSize=11, leading=14, textColor=BLEU, spaceBefore=8, spaceAfter=4),
        "normal": ParagraphStyle("normal_ra", parent=styles["sous_titre"], fontSize=9, leading=12, spaceAfter=2),
    }
    elements = [
        Paragraph("Rapport d'exécution des enseignements", styles["titre"]),
        Paragraph(
            f"{escape(str(rapport.get('libelle') or ''))} — généré le {datetime.now().strftime('%d/%m/%Y')}",
            styles["sous_titre"],
        ),
        Spacer(1, 8),
    ]

    # Résumé global
    elements.append(Paragraph("Synthèse", styles_local["titre_section"]))
    total_aff = rapport.get("total_heures_affectees", 0) or 0
    total_eff = rapport.get("total_heures_effectuees", 0) or 0
    taux = rapport.get("taux_realisation", 0) or 0
    resume = [
        ["Indicateur", "Valeur"],
        ["Nombre total d'enseignants programmés", str(rapport.get("total_enseignants_programmes", 0))],
        ["Nombre total d'heures affectées (planifiées)", f"{total_aff:g} h"],
        ["Nombre total d'heures effectuées", f"{total_eff:g} h"],
        ["Pourcentage des heures effectuées", f"{taux:g} %"],
    ]
    t = Table(resume, colWidths=[11 * cm, 5 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLEU),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, GRIS]),
        ("GRID", (0, 0), (-1, -1), 0.4, GRIS_BORD),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(t)

    # Histogramme heures par mois
    elements.append(Paragraph("Volumes horaires effectués par mois", styles_local["titre_section"]))
    heures_par_mois = rapport.get("heures_par_mois") or []
    if heures_par_mois:
        drawing = Drawing(400, 200)
        bc = VerticalBarChart()
        bc.x = 40
        bc.y = 30
        bc.height = 140
        bc.width = 330
        bc.data = [[float(x.get("heures") or 0) for x in heures_par_mois]]
        bc.categoryAxis.categoryNames = [str(x.get("mois") or "") for x in heures_par_mois]
        bc.categoryAxis.labels.angle = 30
        bc.categoryAxis.labels.fontSize = 7
        bc.categoryAxis.labels.dy = -10
        bc.valueAxis.valueMin = 0
        max_val = max((float(x.get("heures") or 0) for x in heures_par_mois), default=1)
        bc.valueAxis.valueMax = max(1, max_val * 1.15)
        bc.valueAxis.labels.fontSize = 7
        bc.bars[0].fillColor = BLEU
        bc.bars[0].strokeColor = BLEU
        bc.barLabelFormat = '%g'
        bc.barLabels.fontSize = 6
        bc.barLabels.nudge = 5
        drawing.add(bc)
        drawing.add(String(10, 185, "Heures effectuées", fontSize=8, fillColor=BLEU))
        elements.append(drawing)
    else:
        elements.append(Paragraph("Aucune heure effectuée enregistrée sur la période.", styles_local["normal"]))

    # Enseignants par niveau
    elements.append(Paragraph("Nombre d'enseignants par niveau", styles_local["titre_section"]))
    epn = rapport.get("enseignants_par_niveau") or []
    if epn:
        elements.append(_tableau_simple(
            ["Niveau", "Nombre d'enseignants programmés"],
            [[str(x.get("niveau") or "—"), str(x.get("nombre") or 0)] for x in epn],
            [11 * cm, 5 * cm],
        ))
    else:
        elements.append(Paragraph("Aucune donnée.", styles_local["normal"]))

    # ECUE avec enseignants affectés
    elements.append(Paragraph("ECUE avec des enseignants affectés", styles_local["titre_section"]))
    ecues = rapport.get("ecues_affectees") or []
    if ecues:
        elements.append(_tableau_simple(
            ["Code ECUE", "Intitulé ECUE", "Enseignants affectés"],
            [[str(x.get("code") or ""), Paragraph(escape(str(x.get("nom") or "")), styles["cellule"]), Paragraph(escape(str(x.get("enseignants") or "")), styles["cellule"])] for x in ecues],
            [2.5 * cm, 6.5 * cm, 7 * cm],
        ))
    else:
        elements.append(Paragraph("Aucun ECUE avec enseignant affecté.", styles_local["normal"]))

    # Progressions par ECUE
    elements.append(Paragraph("Progressions par ECUE", styles_local["titre_section"]))
    progs = rapport.get("progressions") or []
    if progs:
        rows = []
        for x in progs:
            rows.append([
                str(x.get("code") or ""),
                Paragraph(escape(str(x.get("nom") or "")), styles["cellule"]),
                f"{float(x.get('planifiees') or 0):g} h",
                f"{float(x.get('effectuees') or 0):g} h",
                f"{float(x.get('taux') or 0):g} %",
            ])
        entetes_prog = ["Code ECUE", "Intitulé ECUE", "Heures affectées", "Heures effectuées", "Progression"]
        # Adapter les colonnes numériques au contenu (texte), le reste à l'intitulé.
        from reportlab.pdfbase.pdfmetrics import stringWidth
        def _w(txt, bold=False):
            return stringWidth(str(txt), "Helvetica-Bold" if bold else "Helvetica", 8) + 10
        w_code = max(_w(entetes_prog[0], True), max((_w(r[0]) for r in rows), default=0))
        w_aff = max(_w(entetes_prog[2], True), max((_w(r[2]) for r in rows), default=0))
        w_eff = max(_w(entetes_prog[3], True), max((_w(r[3]) for r in rows), default=0))
        w_prog = max(_w(entetes_prog[4], True), max((_w(r[4]) for r in rows), default=0))
        total = 16.0 * cm
        w_nom = max(4.0 * cm, total - (w_code + w_aff + w_eff + w_prog))
        elements.append(_tableau_simple(entetes_prog, rows, [w_code, w_nom, w_aff, w_eff, w_prog]))
    else:
        elements.append(Paragraph("Aucune donnée de progression.", styles_local["normal"]))

    doc.build(elements)
    tampon.seek(0)
    nom = f"rapport_activites_{datetime.now().strftime('%Y%m%d')}.pdf"
    return tampon, nom
