"""Génération des PDF de notes : relevés, PV de délibération et attestations."""
import re
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session, selectinload

from .config import APP_BASE_URL
from .models import (
    DiplomeDelivre,
    ECUE,
    Enseignant,
    Etudiant,
    Groupe,
    Inscription,
    Niveau,
    Seance,
    Semestre,
    UE,
)
from .notes_service import (
    LIEU_SIGNATURE_DEFAUT,
    libelle_signataire,
    lire_signataires,
    resultat_inscription,
)
from .verification import construire_code

LOGO_CIAR = Path(__file__).resolve().parent / "assets" / "logo_ciar.png"

BLEU = colors.HexColor("#1e3a8a")
BLEU_CLAIR = colors.HexColor("#e0e7ff")
VERT_CLAIR = colors.HexColor("#dcfce7")
ROUGE_CLAIR = colors.HexColor("#fee2e2")
GRIS = colors.HexColor("#f1f5f9")
GRIS_BORD = colors.HexColor("#94a3b8")
TEXTE = colors.HexColor("#0f172a")
TEXTE_DOUX = colors.HexColor("#334155")

MOIS_FR = (
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
)


def _styles(compact: bool = False):
    base = getSampleStyleSheet()

    def taille(normale: float, reduite: float) -> float:
        return reduite if compact else normale

    return {
        "universite": ParagraphStyle(
            "universite", parent=base["Normal"], fontSize=taille(14, 12.5), textColor=BLEU,
            alignment=TA_CENTER, fontName="Helvetica-Bold", leading=taille(17, 15),
        ),
        "ministere": ParagraphStyle(
            "ministere", parent=base["Normal"], fontSize=taille(8.5, 7.6),
            textColor=TEXTE_DOUX, alignment=TA_CENTER, leading=taille(11, 9.5),
        ),
        "departement": ParagraphStyle(
            "departement", parent=base["Normal"], fontSize=taille(11, 9.8),
            textColor=TEXTE, alignment=TA_CENTER, fontName="Helvetica-Bold",
            leading=taille(14, 12),
        ),
        "titre": ParagraphStyle(
            "titre", parent=base["Title"], fontSize=taille(17, 15), textColor=BLEU,
            alignment=TA_CENTER, spaceBefore=taille(6, 4), spaceAfter=2,
        ),
        "sous_titre": ParagraphStyle(
            "sous_titre", parent=base["Normal"], fontSize=taille(9.5, 8.5),
            textColor=TEXTE_DOUX, alignment=TA_CENTER, spaceAfter=taille(8, 6),
        ),
        "libelle": ParagraphStyle(
            "libelle", parent=base["Normal"], fontSize=taille(9, 8),
            textColor=TEXTE_DOUX, leading=taille(11, 9.5),
        ),
        "date_lieu": ParagraphStyle(
            "date_lieu", parent=base["Normal"], fontSize=taille(9.8, 8.8),
            textColor=TEXTE, alignment=TA_RIGHT, leading=taille(12, 10.5),
        ),
        "valeur": ParagraphStyle(
            "valeur", parent=base["Normal"], fontSize=taille(10.5, 9.2), fontName="Helvetica-Bold",
            textColor=TEXTE, leading=taille(12.5, 10.8),
        ),
        "entete": ParagraphStyle(
            "entete", parent=base["Normal"], fontSize=taille(8.6, 7.6), textColor=colors.white,
            alignment=TA_CENTER, fontName="Helvetica-Bold", leading=taille(10.5, 9.2),
        ),
        "cellule": ParagraphStyle(
            "cellule", parent=base["Normal"], fontSize=taille(8.6, 7.6),
            textColor=TEXTE, leading=taille(10.5, 9.2),
        ),
        "cellule_centre": ParagraphStyle(
            "cellule_centre", parent=base["Normal"], fontSize=taille(8.6, 7.6),
            textColor=TEXTE, leading=taille(10.5, 9.2), alignment=TA_CENTER,
        ),
        "ue": ParagraphStyle(
            "ue", parent=base["Normal"], fontSize=taille(8.8, 7.8), textColor=TEXTE,
            leading=taille(10.6, 9.4), fontName="Helvetica-Bold",
        ),
        "total_libelle": ParagraphStyle(
            "total_libelle", parent=base["Normal"], fontSize=taille(9.5, 8.5),
            fontName="Helvetica-Bold", textColor=TEXTE_DOUX, alignment=TA_CENTER,
            leading=taille(11.5, 10),
        ),
        "total_valeur": ParagraphStyle(
            "total_valeur", parent=base["Normal"], fontSize=taille(11.5, 10.2),
            fontName="Helvetica-Bold", textColor=BLEU, alignment=TA_CENTER,
            leading=taille(13.5, 12),
        ),
        "paragraphe": ParagraphStyle(
            "paragraphe", parent=base["Normal"], fontSize=taille(10, 9.2), leading=taille(15, 13),
            alignment=TA_JUSTIFY, textColor=TEXTE,
        ),
        "section": ParagraphStyle(
            "section", parent=base["Normal"], fontSize=taille(11, 9.8),
            textColor=BLEU, fontName="Helvetica-Bold", spaceBefore=taille(4, 3),
            spaceAfter=taille(5, 4), leading=taille(13.5, 11.8),
        ),
        "signature_titre": ParagraphStyle(
            "signature_titre", parent=base["Normal"], fontSize=taille(8.6, 7.8),
            textColor=TEXTE_DOUX, alignment=TA_RIGHT, leading=taille(10.5, 9.5),
        ),
        "signature_nom": ParagraphStyle(
            "signature_nom", parent=base["Normal"], fontSize=taille(10.5, 9.4),
            fontName="Helvetica-Bold", textColor=TEXTE, alignment=TA_RIGHT,
            leading=taille(12.5, 11),
        ),
        "signature_grade": ParagraphStyle(
            "signature_grade", parent=base["Normal"], fontSize=taille(8.8, 8),
            textColor=TEXTE_DOUX, alignment=TA_RIGHT, leading=taille(10.8, 9.8),
        ),
        "qr_legende": ParagraphStyle(
            "qr_legende", parent=base["Normal"], fontSize=taille(7.4, 6.8),
            textColor=TEXTE_DOUX, alignment=TA_CENTER, leading=taille(9.5, 8.5),
        ),
    }


def _pied_de_page(canvas, doc):
    canvas.saveState()
    largeur = doc.pagesize[0]
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(TEXTE_DOUX)
    canvas.drawString(1.2 * cm, 0.7 * cm, "CIAR-Mali · Gestion des notes universitaires")
    canvas.drawRightString(largeur - 1.2 * cm, 0.7 * cm, f"Page {doc.page}")
    canvas.restoreState()


def _nombre(valeur, decimales: int = 2) -> str:
    if valeur is None:
        return "—"
    texte = f"{float(valeur):.{decimales}f}"
    return texte.replace(".", ",")


def _date_fr(valeur) -> str:
    if not valeur:
        return "—"
    if isinstance(valeur, datetime):
        return valeur.strftime("%d/%m/%Y")
    return valeur.strftime("%d/%m/%Y")


def _civilite(sexe: str | None) -> str:
    valeur = (sexe or "").strip().upper()
    if valeur.startswith("F"):
        return "Madame"
    if valeur.startswith("M"):
        return "Monsieur"
    return ""


def _identite_etudiant(etudiant) -> str:
    if etudiant is None:
        return "—"
    civilite = _civilite(getattr(etudiant, "sexe", ""))
    nom = etudiant.nom_complet
    return f"{civilite} {nom}".strip() if civilite else nom


def _mention_naissance(etudiant) -> str:
    if etudiant is None:
        return ""
    sexe = (getattr(etudiant, "sexe", "") or "").strip().upper()
    if sexe.startswith("F"):
        ne = "née"
    elif sexe.startswith("M"):
        ne = "né"
    else:
        ne = "né(e)"
    date_naissance = _date_fr(getattr(etudiant, "date_naissance", None))
    lieu = (getattr(etudiant, "lieu_naissance", "") or "").strip()
    if date_naissance == "—" and not lieu:
        return ""
    if date_naissance == "—":
        return f", {ne} à <b>{escape(lieu)}</b>"
    if not lieu:
        return f", {ne} le <b>{escape(date_naissance)}</b>"
    return f", {ne} le <b>{escape(date_naissance)}</b> à <b>{escape(lieu)}</b>"


def _date_longue_fr(valeur: datetime) -> str:
    """« 05 novembre 2026 » : date lisible sur un document officiel."""
    return f"{valeur.day:02d} {MOIS_FR[valeur.month - 1]} {valeur.year}"


def _nombre_pages(contenu: bytes) -> int:
    return len(re.findall(rb"/Type\s*/Page[^s]", contenu))


def _entete(
    elements,
    styles,
    titre: str,
    sous_titre: str,
    *,
    avec_ministere: bool = True,
    logo_largeur: float = 3.0,
):
    if LOGO_CIAR.exists():
        largeur = logo_largeur * cm
        hauteur = largeur * 337 / 540  # conserve les proportions du logo 540 × 337
        logo = Image(str(LOGO_CIAR), width=largeur, height=hauteur)
        logo.hAlign = "CENTER"
        elements.append(logo)
    if avec_ministere:
        elements.extend(
            [
                Paragraph("RÉPUBLIQUE DU MALI", styles["ministere"]),
                Paragraph(
                    "Ministère de l’Enseignement Supérieur et de la Recherche",
                    styles["ministere"],
                ),
            ]
        )
    elements.extend(
        [
            Paragraph(
                "Centre d’Intelligence Artificielle et de Robotique du Mali (CIAR-Mali)",
                styles["universite"],
            ),
            Paragraph("Département de la Formation", styles["departement"]),
            Spacer(1, 8),
            Paragraph(titre, styles["titre"]),
            Paragraph(sous_titre, styles["sous_titre"]),
        ]
    )


def _date_lieu(etudiant) -> str:
    date_texte = _date_fr(etudiant.date_naissance) if etudiant.date_naissance else ""
    lieu = (etudiant.lieu_naissance or "").strip()
    if date_texte and lieu:
        return f"{date_texte} à {lieu}"
    return date_texte or lieu or "—"


def _identite(inscription: Inscription, semestre: Semestre, styles):
    etudiant = inscription.etudiant
    gauche = [
        [Paragraph("Étudiant(e)", styles["libelle"]), Paragraph(escape(etudiant.nom_complet), styles["valeur"])],
        [Paragraph("Matricule", styles["libelle"]), Paragraph(escape(etudiant.matricule), styles["valeur"])],
        [Paragraph("Filière", styles["libelle"]),
         Paragraph(escape(inscription.filiere_nom or "—"), styles["valeur"])],
    ]
    droite = [
        [Paragraph("Date et Lieu de Naissance", styles["libelle"]),
         Paragraph(escape(_date_lieu(etudiant)), styles["valeur"])],
        [Paragraph("Niveau", styles["libelle"]), Paragraph(escape(inscription.niveau_nom), styles["valeur"])],
        [Paragraph("Semestre", styles["libelle"]),
         Paragraph(escape(f"{semestre.nom} · {semestre.annee}"), styles["valeur"])],
    ]
    tableau = Table(
        [[Table(gauche, colWidths=[3.0 * cm, 5.8 * cm]), Table(droite, colWidths=[4.6 * cm, 4.6 * cm])]],
        colWidths=[8.8 * cm, 9.2 * cm],
    )
    tableau.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    return tableau


def _ville_signature(signataires: dict | None) -> str:
    ville = (signataires or {}).get("ville") or LIEU_SIGNATURE_DEFAUT
    return str(ville).strip() or LIEU_SIGNATURE_DEFAUT


def _date_signature(styles, ville: str, largeur: float = 9 * cm):
    """Ligne « Fait à <ville>, le <date> » alignée à droite, avant le bloc signature."""
    ligne = Table(
        [
            [
                Paragraph(
                    f"Fait à {escape(ville)}, le {_date_longue_fr(datetime.now())}",
                    styles["date_lieu"],
                )
            ]
        ],
        colWidths=[largeur],
    )
    ligne.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    ligne.hAlign = "RIGHT"
    return ligne


def _bloc_signature(
    styles, signataire: dict | None, largeur: float = 8.5 * cm, espace: int = 26
):
    """Bloc « fonction / espace de signature / grade abrégé + nom / grade complet »."""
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
    tableau.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("LINEBELOW", (0, 2), (-1, 2), 0.7, colors.HexColor("#64748b")),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ]
        )
    )
    tableau.hAlign = "RIGHT"
    return tableau


def _resultat_pour(db: Session, inscription: Inscription, semestre_id: int, session: int) -> dict:
    from .models import ResultatSemestre

    donnees = resultat_inscription(db, inscription, semestre_id, session)
    resultat = (
        db.query(ResultatSemestre)
        .filter(
            ResultatSemestre.inscription_id == inscription.id,
            ResultatSemestre.semestre_id == semestre_id,
            ResultatSemestre.session == session,
        )
        .first()
    )
    donnees["decision"] = resultat.decision if resultat and resultat.decision else donnees["statut"]
    donnees["verrouille"] = bool(resultat.verrouille) if resultat else False
    donnees["deliberation"] = resultat
    return donnees


def _url_verification(code: str, base_url: str | None) -> str:
    """URL publique ouverte par le QR code (page Flutter sous `/app/`)."""
    racine = (base_url or APP_BASE_URL or "http://127.0.0.1:8000").strip().rstrip("/")
    if racine.endswith("/app"):
        racine = racine[: -len("/app")]
    return f"{racine}/app/?code={quote(code, safe='')}"


def _qr_code(url: str, taille_cm: float) -> Drawing:
    """QR code ReportLab, mis à l'échelle sans dépendance Pillow/qrcode."""
    widget = QrCodeWidget(url)
    x1, y1, x2, y2 = widget.getBounds()
    cote = taille_cm * cm
    dessin = Drawing(cote, cote)
    widget.x, widget.y = -x1, -y1
    dessin.add(widget)
    dessin.scale(cote / (x2 - x1), cote / (y2 - y1))
    return dessin


def generer_pdf_releve(
    db: Session,
    inscription_id: int,
    semestre_id: int,
    session: int = 1,
    base_url: str | None = None,
) -> tuple[BytesIO, str]:
    inscription = db.get(Inscription, inscription_id)
    if not inscription:
        raise ValueError("Inscription introuvable")
    semestre = db.get(Semestre, semestre_id)
    if not semestre:
        raise ValueError("Semestre introuvable")

    donnees = _resultat_pour(db, inscription, semestre_id, session)
    signataires = lire_signataires(db)
    code = construire_code(
        {
            "m": inscription.etudiant.matricule,
            "n": inscription.etudiant.nom_complet,
            "s": semestre.nom,
            "a": semestre.annee,
            "e": session,
            "v": donnees.get("moyenne"),
            "c": donnees.get("credits_obtenus"),
            "t": donnees.get("credits_total"),
            "d": donnees.get("decision"),
            "g": datetime.now().date().isoformat(),
        }
    )
    url_qr = _url_verification(code, base_url)

    def construire(compact: bool) -> BytesIO:
        styles = _styles(compact=compact)
        elements = []
        _entete(
            elements,
            styles,
            "RELEVÉ DE NOTES",
            f"{escape(semestre.nom)} · Année universitaire {escape(semestre.annee)} · Session {session}",
            avec_ministere=False,
            logo_largeur=3.8 if compact else 4.4,
        )
        elements.append(_identite(inscription, semestre, styles))
        elements.append(Spacer(1, 7 if compact else 10))

        points_final = float(donnees.get("points_jury") or 0)
        # Sans pondération, seuls les coefficients des UE sont affichés.
        afficher_coefficient_ecue = bool(donnees.get("ponderation_ecue"))
        afficher_colonne_jury = any(
            abs(float(bloc.get("points_jury") or 0)) > 1e-9
            or any(
                abs(float(ecue.get("points_jury") or 0)) > 1e-9
                for ecue in bloc.get("ecues", [])
            )
            for bloc in donnees["ues"]
        )
        afficher_synthese_jury = abs(points_final) > 1e-9

        if afficher_colonne_jury:
            largeurs = [
                2.1 * cm,
                4.5 * cm,
                1.35 * cm,
                1.2 * cm,
                1.6 * cm,
                2.05 * cm,
                1.6 * cm,
                1.25 * cm,
                2.35 * cm,
            ]
        else:
            largeurs = [
                2.0 * cm,
                5.1 * cm,
                1.45 * cm,
                1.05 * cm,
                1.8 * cm,
                2.1 * cm,
                1.95 * cm,
                2.55 * cm,
            ]

        entetes = [
            "Code",
            "Intitulé",
            "Crédits",
            "Coef.",
            "CC /20",
            "Examen /20",
            "Moy. /20",
        ]
        if afficher_colonne_jury:
            entetes.append("Points jury")
        entetes.append("Statut")
        lignes = [[Paragraph(libelle, styles["entete"]) for libelle in entetes]]

        def points_affiches(valeur) -> str:
            if valeur is None or abs(float(valeur)) < 1e-9:
                return "—"
            return _nombre(valeur)

        fonds = []
        for bloc in donnees["ues"]:
            index = len(lignes)
            cellules = [
                Paragraph(escape(bloc["code"]), styles["ue"]),
                Paragraph(escape(bloc["nom"]), styles["ue"]),
                Paragraph(str(bloc["credits"]), styles["cellule_centre"]),
                Paragraph(str(bloc["coefficient"] or "—"), styles["cellule_centre"]),
                # Les UE n'affichent que leur moyenne : ni CC, ni examen.
                Paragraph("", styles["cellule_centre"]),
                Paragraph("", styles["cellule_centre"]),
                Paragraph(_nombre(bloc["moyenne"]), styles["cellule_centre"]),
            ]
            if afficher_colonne_jury:
                cellules.append(
                    Paragraph(
                        points_affiches(bloc.get("points_jury")),
                        styles["cellule_centre"],
                    )
                )
            cellules.append(Paragraph(escape(bloc["statut"]), styles["cellule_centre"]))
            lignes.append(cellules)
            fonds.append(("BACKGROUND", (0, index), (-1, index), BLEU_CLAIR))
            for ecue in bloc["ecues"]:
                index = len(lignes)
                statut_ecue = ""
                moyenne_validation = ecue.get("moyenne_jury", ecue["moyenne"])
                if not donnees.get("compensation_ecue", True) and moyenne_validation is not None:
                    statut_ecue = "Validé" if moyenne_validation >= 10 else "Non validé"
                cellules = [
                    Paragraph(f"&nbsp;&nbsp;{escape(ecue['code'])}", styles["cellule"]),
                    Paragraph(escape(ecue["nom"]), styles["cellule"]),
                    Paragraph(str(ecue.get("credits") or "—"), styles["cellule_centre"]),
                    Paragraph(
                        str(ecue["coefficient"] or "—")
                        if afficher_coefficient_ecue
                        else "",
                        styles["cellule_centre"],
                    ),
                    Paragraph(_nombre(ecue.get("cc")), styles["cellule_centre"]),
                    Paragraph(_nombre(ecue.get("examen")), styles["cellule_centre"]),
                    Paragraph(_nombre(ecue["moyenne"]), styles["cellule_centre"]),
                ]
                if afficher_colonne_jury:
                    cellules.append(
                        Paragraph(
                            points_affiches(ecue.get("points_jury")),
                            styles["cellule_centre"],
                        )
                    )
                cellules.append(Paragraph(statut_ecue, styles["cellule_centre"]))
                lignes.append(cellules)

        padding = 2.6 if compact else 3.6
        tableau = Table(lignes, colWidths=largeurs, repeatRows=1)
        style = [
            ("BACKGROUND", (0, 0), (-1, 0), BLEU),
            ("GRID", (0, 0), (-1, -1), 0.5, GRIS_BORD),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), padding),
            ("BOTTOMPADDING", (0, 0), (-1, -1), padding),
            ("LEFTPADDING", (0, 0), (-1, -1), 3.5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
        ]
        style.extend(fonds)
        tableau.setStyle(TableStyle(style))
        elements.append(tableau)
        elements.append(Spacer(1, 7 if compact else 9))

        blocs_synthese = [
            [
                Paragraph("Moyenne générale", styles["total_libelle"]),
                Paragraph(f"{_nombre(donnees['moyenne'])} / 20", styles["total_valeur"]),
            ],
            [
                Paragraph("Crédits obtenus", styles["total_libelle"]),
                Paragraph(
                    f"{donnees['credits_obtenus']} / {donnees['credits_total']}",
                    styles["total_valeur"],
                ),
            ],
        ]
        if afficher_synthese_jury:
            blocs_synthese.append(
                [
                    Paragraph("Points jury", styles["total_libelle"]),
                    Paragraph(_nombre(points_final), styles["total_valeur"]),
                ]
            )
        blocs_synthese.append(
            [
                Paragraph("Décision", styles["total_libelle"]),
                Paragraph(escape(donnees["decision"]), styles["total_valeur"]),
            ]
        )
        largeur_synthese = 18.0 / len(blocs_synthese) * cm
        synthese = Table(
            [blocs_synthese],
            colWidths=[largeur_synthese] * len(blocs_synthese),
        )
        synthese.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 6 if compact else 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6 if compact else 7),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("LINEABOVE", (0, 0), (-1, 0), 0.9, BLEU),
                    ("GRID", (0, 0), (-1, -1), 0.5, GRIS_BORD),
                    ("BACKGROUND", (0, 0), (-1, -1), GRIS),
                ]
            )
        )
        elements.append(synthese)
        elements.append(Spacer(1, 10 if compact else 14))

        date_ligne = _date_signature(styles, _ville_signature(signataires))
        signature = _bloc_signature(
            styles,
            signataires.get("releve"),
            largeur=9 * cm,
            espace=16 if compact else 22,
        )
        # Le QR code est placé à gauche de la date et de la signature : on peut
        # ainsi l'agrandir sans repousser le relevé sur une deuxième page.
        qr_cellule = Table(
            [
                [_qr_code(url_qr, 3.6 if compact else 4.2)],
                [
                    Paragraph(
                        "Scanner ce code pour vérifier l’authenticité du relevé "
                        "dans l’application CIAR-Mali.",
                        styles["qr_legende"],
                    )
                ],
            ],
            colWidths=[8.4 * cm],
        )
        qr_cellule.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 1), (0, 1), 5),
                ]
            )
        )
        bloc_final = Table(
            [[qr_cellule, [date_ligne, Spacer(1, 6), signature]]],
            colWidths=[8.4 * cm, 9.8 * cm],
        )
        bloc_final.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        elements.append(bloc_final)

        tampon = BytesIO()
        doc = SimpleDocTemplate(
            tampon,
            pagesize=A4,
            leftMargin=1.4 * cm,
            rightMargin=1.4 * cm,
            topMargin=1.0 * cm,
            bottomMargin=1.15 * cm,
            title="Relevé de notes",
        )
        doc.build(elements, onFirstPage=_pied_de_page, onLaterPages=_pied_de_page)
        tampon.seek(0)
        return tampon

    tampon = construire(False)
    # Un relevé doit tenir sur une seule page : on resserre la mise en page
    # si le contenu déborde légèrement sur une deuxième page.
    if _nombre_pages(tampon.getvalue()) > 1:
        tampon = construire(True)
    return tampon, f"releve_{inscription.etudiant.matricule}_{semestre_id}_S{session}.pdf"


def generer_pdf_pv(
    db: Session, semestre_id: int, niveau_id: int | None = None, session: int = 1
) -> tuple[BytesIO, str]:
    from .notes_service import calculer_semestre

    semestre = db.get(Semestre, semestre_id)
    if not semestre:
        raise ValueError("Semestre introuvable")
    resultats = calculer_semestre(db, semestre_id, session, niveau_id)
    signataires = lire_signataires(db)
    styles = _styles()
    elements = []
    sous_titre = f"{escape(semestre.nom)} · {escape(semestre.annee)} · Session {session}"
    _entete(elements, styles, "PROCÈS-VERBAL DE DÉLIBÉRATION", sous_titre,avec_ministere=False,)
    elements.append(
        Paragraph(
            f"Le jury, réuni le {datetime.now().strftime('%d/%m/%Y')}, après examen des résultats, "
            f"arrête les décisions suivantes pour {len(resultats)} étudiant(s).",
            styles["paragraphe"],
        )
    )
    elements.append(Spacer(1, 10))

    lignes = [
        [
            Paragraph("Rang", styles["entete"]),
            Paragraph("Matricule", styles["entete"]),
            Paragraph("Étudiant", styles["entete"]),
            Paragraph("Niveau", styles["entete"]),
            Paragraph("Moyenne", styles["entete"]),
            Paragraph("Crédits", styles["entete"]),
            Paragraph("Statut", styles["entete"]),
            Paragraph("Décision", styles["entete"]),
        ]
    ]
    tries = sorted(resultats, key=lambda r: r.moyenne, reverse=True)
    for rang, resultat in enumerate(tries, start=1):
        lignes.append(
            [
                Paragraph(str(rang), styles["cellule_centre"]),
                Paragraph(escape(resultat.matricule), styles["cellule"]),
                Paragraph(escape(resultat.etudiant_nom), styles["cellule"]),
                Paragraph(escape(resultat.niveau_nom or "—"), styles["cellule"]),
                Paragraph(_nombre(resultat.moyenne), styles["cellule_centre"]),
                Paragraph(f"{resultat.credits_obtenus}/{resultat.credits_total}", styles["cellule_centre"]),
                Paragraph(escape(resultat.statut), styles["cellule_centre"]),
                Paragraph(escape(resultat.decision or "—"), styles["cellule_centre"]),
            ]
        )
    tableau = Table(
        lignes,
        colWidths=[1.3 * cm, 2.8 * cm, 5.5 * cm, 3.6 * cm, 2.0 * cm, 1.9 * cm, 3.6 * cm, 3.0 * cm],
        repeatRows=1,
    )
    tableau.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), BLEU),
                ("GRID", (0, 0), (-1, -1), 0.4, GRIS_BORD),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, GRIS]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(tableau)
    elements.append(Spacer(1, 18))
    elements.append(
        KeepTogether(
            [
                _date_signature(styles, _ville_signature(signataires)),
                Spacer(1, 6),
                _bloc_signature(styles, signataires.get("pv"), largeur=9 * cm),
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
        title="Procès-verbal de délibération",
    )
    doc.build(elements, onFirstPage=_pied_de_page, onLaterPages=_pied_de_page)
    tampon.seek(0)
    suffixe = f"niveau_{niveau_id}" if niveau_id else "tous_niveaux"
    return tampon, f"pv_deliberation_{semestre_id}_{suffixe}_S{session}.pdf"


def generer_pdf_attestation(
    db: Session, inscription_id: int, semestre_id: int, session: int = 1
) -> tuple[BytesIO, str]:
    inscription = db.get(Inscription, inscription_id)
    if not inscription:
        raise ValueError("Inscription introuvable")
    semestre = db.get(Semestre, semestre_id)
    if not semestre:
        raise ValueError("Semestre introuvable")
    donnees = _resultat_pour(db, inscription, semestre_id, session)
    etudiant = inscription.etudiant
    signataires = lire_signataires(db)
    fonction = signataires.get("attestation").get("fonction")
    styles = _styles()
    elements = []
    _entete(
        elements,
        styles,
        "ATTESTATION DE RÉSULTATS",
        f"{escape(semestre.nom)} · Année universitaire {escape(semestre.annee)}",
        avec_ministere=False,
    )
    elements.append(Spacer(1, 16))
    elements.append(
        Paragraph(
            #"Le Centre d’Intelligence Artificielle et de Robotique du Mali (CIAR-Mali) atteste que "
            f"<b>{escape(fonction)}</b> du Centre d’Intelligence Artificielle et de Robotique du Mali (CIAR-Mali), atteste que, "
            f"<b>{escape(etudiant.nom_complet)}</b>, matricule "
            f"<b>{escape(etudiant.matricule)}</b>, "
            f"inscrit(e) en <b>{escape(inscription.niveau_nom)}</b> "
            f"({escape(inscription.filiere_nom or '—')}), a obtenu les résultats suivants "
            f"au titre du <b>{escape(semestre.nom)}</b> de l’année universitaire "
            f"<b>{escape(semestre.annee)}</b> :",
            styles["paragraphe"],
        )
    )
    elements.append(Spacer(1, 14))

    lignes = [
        ["Moyenne générale", f"{_nombre(donnees['moyenne'])} / 20"],
        ["Crédits obtenus", f"{donnees['credits_obtenus']} / {donnees['credits_total']}"],
        ["Mention", donnees["mention"] or "—"],
        ["Décision du jury", donnees["decision"]],
        ["Session", str(session)],
    ]
    tableau = Table(lignes, colWidths=[7 * cm, 9 * cm])
    tableau.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#475569")),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica-Bold"),
                ("BACKGROUND", (0, 0), (0, -1), GRIS),
                ("GRID", (0, 0), (-1, -1), 0.4, GRIS_BORD),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elements.append(tableau)
    elements.append(Spacer(1, 20))
    elements.append(
        Paragraph(
            "La présente attestation est délivrée à l’intéressé(e) pour servir et valoir ce que de droit.",
            styles["paragraphe"],
        )
    )
    elements.append(Spacer(1, 20))
    signature = _bloc_signature(styles, signataires.get("attestation"), largeur=9 * cm)
    elements.append(
        KeepTogether(
            [
                _date_signature(styles, _ville_signature(signataires)),
                Spacer(1, 6),
                signature,
            ]
        )
    )

    tampon = BytesIO()
    doc = SimpleDocTemplate(
        tampon,
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.4 * cm,
        bottomMargin=1.3 * cm,
        title="Attestation de résultats",
    )
    doc.build(elements, onFirstPage=_pied_de_page, onLaterPages=_pied_de_page)
    tampon.seek(0)
    return (
        tampon,
        f"attestation_{etudiant.matricule}_{semestre_id}_S{session}.pdf",
    )


# ============================================ Passages et attestations de diplôme
def _libelle_niveau(niveau: Niveau | None) -> str:
    if niveau is None:
        return ""
    nom = (niveau.nom or "").strip()
    filiere = niveau.filiere.nom if niveau.filiere else ""
    if filiere and filiere.lower() not in nom.lower():
        return f"{nom} — {filiere}"
    return nom


def _texte_semestres(resultat: dict) -> str:
    noms = [detail.get("semestre") or "" for detail in resultat.get("semestres", [])]
    return " / ".join(nom for nom in noms if nom) or "—"


def generer_pdf_passages(
    db: Session,
    annee: str,
    session: int = 1,
    mode: str = "10",
    seuil_dettes: float = 80,
    moyenne_passage: float = 10,
    niveau_id: int | None = None,
) -> tuple[BytesIO, str]:
    """Liste globale des étudiants admis en classe supérieure."""
    from .notes_service import resultats_passage

    resultats = resultats_passage(
        db,
        annee=annee,
        session=session,
        mode=mode,
        seuil_dettes=seuil_dettes,
        moyenne_passage=moyenne_passage,
        niveau_id=niveau_id,
    )
    admis = [resultat for resultat in resultats if resultat["admis"]]
    niveau = db.get(Niveau, niveau_id) if niveau_id else None
    libelle = _libelle_niveau(niveau) if niveau else "toutes filières"
    titre = (
        f"Liste des étudiants de {niveau.nom} admis en classe supérieure"
        if niveau
        else "Liste des étudiants admis en classe supérieure"
    )
    sous_titre = f"{libelle} · Année universitaire {annee} · Session {session}"

    styles = _styles()
    elements = []
    _entete(elements, styles, escape(titre), escape(sous_titre), avec_ministere=False)
    elements.append(Spacer(1, 10))
    elements.append(
        Paragraph(
            f"{len(admis)} étudiant(s) admis sur {len(resultats)} inscrit(s). "
            f"Mode de passage : {escape(str(mode))}.",
            styles["paragraphe"],
        )
    )
    elements.append(Spacer(1, 10))

    entetes = [
        "Matricule",
        "Étudiant",
        "Semestre",
        "Moyenne annuelle",
        "Crédit",
        "% crédit",
        "Décision",
        "Passage",
    ]
    lignes = [[Paragraph(escape(entete), styles["entete"]) for entete in entetes]]
    for resultat in admis:
        lignes.append(
            [
                Paragraph(escape(resultat.get("matricule") or "—"), styles["cellule_centre"]),
                Paragraph(escape(resultat.get("etudiant") or "—"), styles["cellule"]),
                Paragraph(escape(_texte_semestres(resultat)), styles["cellule_centre"]),
                Paragraph(_nombre(resultat.get("moyenne_annee")), styles["cellule_centre"]),
                Paragraph(
                    f"{resultat.get('credits_obtenus', 0)} / {resultat.get('credits_total', 0)}",
                    styles["cellule_centre"],
                ),
                Paragraph(
                    f"{_nombre(resultat.get('pourcentage_credits'), 1)} %",
                    styles["cellule_centre"],
                ),
                Paragraph(escape(resultat.get("decision") or "—"), styles["cellule"]),
                Paragraph(escape(resultat.get("niveau_suivant") or "—"), styles["cellule"]),
            ]
        )
    tableau = Table(
        lignes,
        colWidths=[
            2.6 * cm, 4.4 * cm, 3.0 * cm, 2.5 * cm,
            2.2 * cm, 2.0 * cm, 4.2 * cm, 4.6 * cm,
        ],
        repeatRows=1,
    )
    tableau.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), BLEU),
                ("GRID", (0, 0), (-1, -1), 0.4, GRIS_BORD),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, GRIS]),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(tableau)
    elements.append(Spacer(1, 2))

    signataires = lire_signataires(db)
    signature = _bloc_signature(styles, signataires.get("attestation"), largeur=9 * cm)
    elements.append(
        KeepTogether(
            [
                _date_signature(styles, _ville_signature(signataires)),
                Spacer(1, 2),
                signature,
            ]
        )
    )
    elements.append(Spacer(1, 10))
    elements.append(
        Paragraph(
            f"Année universitaire : <b>{escape(annee)}</b>",
            styles["paragraphe"],
        )
    )

    tampon = BytesIO()
    doc = SimpleDocTemplate(
        tampon,
        pagesize=landscape(A4),
        leftMargin=1.4 * cm,
        rightMargin=1.4 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.1 * cm,
        title="Liste des étudiants admis en classe supérieure",
    )
    doc.build(elements, onFirstPage=_pied_de_page, onLaterPages=_pied_de_page)
    tampon.seek(0)
    suffixe = f"niveau_{niveau_id}" if niveau_id else "tous_niveaux"
    return tampon, f"passages_{suffixe}_{annee}.pdf"


def _resultat_passage_inscription(
    db: Session,
    inscription: Inscription,
    session: int,
    mode: str,
    seuil_dettes: float,
    moyenne_passage: float,
) -> dict | None:
    from .notes_service import resultats_passage

    resultats = resultats_passage(
        db,
        annee=inscription.annee,
        session=session,
        mode=mode,
        seuil_dettes=seuil_dettes,
        moyenne_passage=moyenne_passage,
        niveau_id=inscription.niveau_id,
        inscription_id=inscription.id,
    )
    return next(
        (
            resultat
            for resultat in resultats
            if resultat["inscription_id"] == inscription.id
        ),
        None,
    )


def generer_pdf_releve_passage(
    db: Session,
    inscription_id: int,
    session: int = 1,
    mode: str = "10",
    seuil_dettes: float = 80,
    moyenne_passage: float = 10,
    base_url: str | None = None,
) -> tuple[BytesIO, str]:
    """Relevé récapitulatif de passage d'un étudiant."""
    inscription = db.get(Inscription, inscription_id)
    if not inscription:
        raise ValueError("Inscription introuvable")
    resultat = _resultat_passage_inscription(
        db, inscription, session, mode, seuil_dettes, moyenne_passage
    )
    if resultat is None:
        raise ValueError("Aucun résultat de passage pour cet étudiant")

    etudiant = inscription.etudiant
    styles = _styles()
    elements = []
    _entete(
        elements,
        styles,
        "RELEVÉ RÉCAPITULATIF DE PASSAGE",
        f"{escape(inscription.niveau_nom or '—')} · "
        f"Année universitaire {escape(inscription.annee)}",
        avec_ministere=False,
    )
    elements.append(Spacer(1, 12))

    identite = [
        ["Année universitaire", inscription.annee],
        ["Filière", inscription.filiere_nom or "—"],
        ["Niveau", inscription.niveau_nom or "—"],
        ["Matricule", etudiant.matricule if etudiant else "—"],
        ["Prénom et nom", etudiant.nom_complet if etudiant else "—"],
        ["Date de naissance", _date_fr(etudiant.date_naissance) if etudiant else "—"],
    ]
    tableau_identite = Table(
        [
            [
                Paragraph(escape(libelle), styles["libelle"]),
                Paragraph(escape(str(valeur)), styles["valeur"]),
            ]
            for libelle, valeur in identite
        ],
        colWidths=[5 * cm, 11 * cm],
    )
    tableau_identite.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, GRIS_BORD),
                ("BACKGROUND", (0, 0), (0, -1), GRIS),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    elements.append(tableau_identite)
    elements.append(Spacer(1, 14))

    details = resultat.get("semestres", [])
    noms_semestres = [
        str(detail.get("semestre") or "—") for detail in details
    ]
    elements.append(Paragraph("Détail des semestres", styles["section"]))
    lignes = [
        [
            Paragraph("Semestre", styles["entete"]),
            Paragraph("Moyenne", styles["entete"]),
            Paragraph("Crédits obtenus", styles["entete"]),
            Paragraph("Crédits total", styles["entete"]),
            Paragraph("Statut", styles["entete"]),
        ]
    ]
    for detail in details:
        lignes.append(
            [
                Paragraph(escape(detail.get("semestre") or "—"), styles["cellule_centre"]),
                Paragraph(_nombre(detail.get("moyenne")), styles["cellule_centre"]),
                Paragraph(str(detail.get("credits_obtenus", 0)), styles["cellule_centre"]),
                Paragraph(str(detail.get("credits_total", 0)), styles["cellule_centre"]),
                Paragraph(escape(detail.get("statut") or "—"), styles["cellule_centre"]),
            ]
        )
    tableau = Table(
        lignes,
        colWidths=[4.2 * cm, 3.2 * cm, 3.4 * cm, 3.2 * cm, 4.0 * cm],
        repeatRows=1,
    )
    tableau.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), BLEU),
                ("GRID", (0, 0), (-1, -1), 0.4, GRIS_BORD),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, GRIS]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(tableau)
    elements.append(Spacer(1, 12))

    elements.append(
        Paragraph("Récapitulatif des deux semestres", styles["section"])
    )
    if noms_semestres:
        elements.append(
            Paragraph(
                escape(
                    "Semestres pris en compte : " + " + ".join(noms_semestres)
                ),
                styles["libelle"],
            )
        )
        elements.append(Spacer(1, 6))

    recapitulatif = [
        ["Moyenne annuelle des deux semestres", _nombre(resultat.get("moyenne_annee"))],
        [
            "Crédits obtenus",
            f"{resultat.get('credits_obtenus', 0)} / {resultat.get('credits_total', 0)}",
        ],
        [
            "Pourcentage de crédits obtenus",
            f"{_nombre(resultat.get('pourcentage_credits'), 1)} %",
        ],
        ["Décision du jury", resultat.get("decision") or "—"],
        [
            "Passage",
            (resultat.get("niveau_suivant") or "—")
            if resultat.get("admis")
            else "—",
        ],
    ]
    tableau_recap = Table(
        [
            [
                Paragraph(escape(libelle), styles["libelle"]),
                Paragraph(escape(str(valeur)), styles["valeur"]),
            ]
            for libelle, valeur in recapitulatif
        ],
        colWidths=[7 * cm, 9 * cm],
    )
    tableau_recap.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, GRIS_BORD),
                ("BACKGROUND", (0, 0), (0, -1), GRIS),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    elements.append(tableau_recap)
    elements.append(Spacer(1, 10))

    signataires = lire_signataires(db)
    code = construire_code(
        {
            "m": etudiant.matricule if etudiant else "",
            "n": etudiant.nom_complet if etudiant else "",
            "s": inscription.niveau_nom or "Passage",
            "a": inscription.annee or "",
            "e": session,
            "v": resultat.get("moyenne_annee") or 0,
            "c": resultat.get("credits_obtenus", 0),
            "t": resultat.get("credits_total", 0),
            "d": "PASSAGE",
            "g": datetime.now().date().isoformat(),
        }
    )
    url_qr = _url_verification(code, base_url)
    date_ligne = _date_signature(styles, _ville_signature(signataires))
    signature = _bloc_signature(styles, signataires.get("releve"), largeur=9 * cm)
    qr_cellule = Table(
        [
            [_qr_code(url_qr, 3.6)],
            [
                Paragraph(
                    "Scanner ce code pour vérifier l'authenticité du relevé "
                    "dans l'application CIAR-Mali.",
                    styles["qr_legende"],
                )
            ],
        ],
        colWidths=[8.0 * cm],
    )
    qr_cellule.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 1), (0, 1), 5),
            ]
        )
    )
    bloc_final = Table(
        [[qr_cellule, [date_ligne, Spacer(1, 4), signature]]],
        colWidths=[8.0 * cm, 8.8 * cm],
    )
    bloc_final.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    elements.append(KeepTogether([bloc_final]))

    tampon = BytesIO()
    doc = SimpleDocTemplate(
        tampon,
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.4 * cm,
        bottomMargin=1.3 * cm,
        title="Relevé récapitulatif de passage",
    )
    doc.build(elements, onFirstPage=_pied_de_page, onLaterPages=_pied_de_page)
    tampon.seek(0)
    return tampon, f"passage_{etudiant.matricule if etudiant else inscription_id}.pdf"


def generer_pdf_diplome(
    db: Session, etudiant_id: int, cycle: str | None = None, base_url: str | None = None
) -> tuple[BytesIO, str]:
    """Attestation de réussite d'un diplôme (Licence, Master, Grade d'ingénieur)."""
    from .notes_service import diplome_etudiant

    diplomes = [
        diplome
        for diplome in diplome_etudiant(db, etudiant_id)
        if diplome["eligible"]
    ]
    if cycle:
        diplomes = [diplome for diplome in diplomes if diplome["cycle"] == cycle]
    if not diplomes:
        raise ValueError("Aucun diplôme validé pour cet étudiant")
    diplome = diplomes[0]
    etudiant = db.get(Etudiant, etudiant_id)
    if etudiant is None:
        raise ValueError("Étudiant introuvable")

    signataires = lire_signataires(db)
    signataire = signataires.get("attestation")
    fonction = (signataire or {}).get("fonction") or "L’autorité compétente"
    styles = _styles()
    elements = []
    _entete(
        elements,
        styles,
        "ATTESTATION DE RÉUSSITE DE DIPLÔME",
        f"Diplôme : {escape(diplome['diplome'])}",
        avec_ministere=False,
    )
    elements.append(Spacer(1, 18))
    filiere = diplome.get("filiere") or "—"
    elements.append(
        Paragraph(
            f"<b>{escape(fonction)}</b> du Centre d’Intelligence Artificielle et de "
            "Robotique du Mali (CIAR-Mali), atteste que, "
            f"<b>{escape(_identite_etudiant(etudiant))}</b>, matricule "
            f"<b>{escape(etudiant.matricule)}</b>"
            f"{_mention_naissance(etudiant)}, "
            f"a satisfait aux épreuves et aux conditions d'obtention du diplôme de <b>{escape(diplome['diplome'])}</b>, "
            f"filière <b>{escape(filiere)}</b>, "
            f"au titre de l’année universitaire "
            f"<b>{escape(diplome['annee_validation'] or '—')}</b>.",
            styles["paragraphe"],
        )
    )
    elements.append(Spacer(1, 14))
    lignes = [
        ["Diplôme obtenu", diplome["diplome"]],
        ["Filière", filiere],
        ["Moyenne", _nombre(diplome.get("moyenne")) if diplome.get("moyenne") is not None else "—"],
        ["Mention", diplome.get("mention") or "—"],
        ["Année universitaire de validation", diplome["annee_validation"] or "—"],
    ]
    tableau = Table(
        [
            [
                Paragraph(escape(libelle), styles["libelle"]),
                Paragraph(escape(str(valeur)), styles["valeur"]),
            ]
            for libelle, valeur in lignes
        ],
        colWidths=[7 * cm, 9 * cm],
    )
    tableau.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, GRIS_BORD),
                ("BACKGROUND", (0, 0), (0, -1), GRIS),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elements.append(tableau)
    elements.append(Spacer(1, 20))
    elements.append(
        Paragraph(
            "La présente attestation est délivrée à l’intéressé(e) pour servir "
            "et valoir ce que de droit.",
            styles["paragraphe"],
        )
    )
    elements.append(Spacer(1, 20))
    code = construire_code(
        {
            "m": etudiant.matricule or "",
            "n": etudiant.nom_complet,
            "s": diplome.get("diplome") or "Diplôme",
            "a": diplome.get("annee_validation") or "",
            "e": 0,
            "v": float(diplome.get("moyenne") or 0),
            "c": 0,
            "t": 0,
            "d": "DIPLOME",
            "g": datetime.now().date().isoformat(),
        }
    )
    url_qr = _url_verification(code, base_url)
    date_ligne = _date_signature(styles, _ville_signature(signataires))
    signature = _bloc_signature(styles, signataire, largeur=9 * cm)
    qr_cellule = Table(
        [
            [_qr_code(url_qr, 3.8)],
            [
                Paragraph(
                    "Scanner ce code pour vérifier l'authenticité de l'attestation "
                    "dans l'application CIAR-Mali.",
                    styles["qr_legende"],
                )
            ],
        ],
        colWidths=[8.0 * cm],
    )
    qr_cellule.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 1), (0, 1), 5),
            ]
        )
    )
    bloc_final = Table(
        [[qr_cellule, [date_ligne, Spacer(1, 6), signature]]],
        colWidths=[8.0 * cm, 8.8 * cm],
    )
    bloc_final.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    elements.append(KeepTogether([bloc_final]))

    tampon = BytesIO()
    doc = SimpleDocTemplate(
        tampon,
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.4 * cm,
        bottomMargin=1.3 * cm,
        title="Attestation de réussite de diplôme",
    )
    doc.build(elements, onFirstPage=_pied_de_page, onLaterPages=_pied_de_page)
    tampon.seek(0)
    return tampon, f"attestation_diplome_{etudiant.matricule}_{diplome['cycle']}.pdf"


def generer_pdf_diplome_importe(db: Session, diplome_id: int, base_url: str | None = None) -> tuple[BytesIO, str]:
    """Attestation de réussite pour un diplôme importé (liste historique)."""
    diplome = db.get(DiplomeDelivre, diplome_id)
    if diplome is None:
        raise ValueError("Diplôme importé introuvable")

    signataires = lire_signataires(db)
    signataire = signataires.get("attestation")
    fonction = (signataire or {}).get("fonction") or "L’autorité compétente"
    styles = _styles()
    elements = []
    _entete(
        elements,
        styles,
        "ATTESTATION DE RÉUSSITE DE DIPLÔME",
        f"Diplôme : {escape(diplome.diplome or '—')}",
        avec_ministere=False,
    )
    elements.append(Spacer(1, 18))

    civilite = _civilite(diplome.sexe)
    nom_complet = diplome.nom_complet or "—"
    identite = f"{civilite} {nom_complet}".strip() if civilite else nom_complet
    naissance = _mention_naissance(
        type(
            "Obj",
            (),
            {
                "sexe": diplome.sexe,
                "date_naissance": diplome.date_naissance,
                "lieu_naissance": diplome.lieu_naissance,
            },
        )()
    )
    filiere = diplome.filiere or "—"
    elements.append(
        Paragraph(
            f"<b>{escape(fonction)}</b> du Centre d’Intelligence Artificielle et de "
            "Robotique du Mali (CIAR-Mali), atteste que, "
            f"<b>{escape(identite)}</b>, matricule "
            f"<b>{escape(diplome.matricule or '—')}</b>"
            f"{naissance}, "
            f"a satisfait aux épreuves et aux conditions d'obtention du diplôme de <b>{escape(diplome.diplome or '—')}</b>, "
            f"filière <b>{escape(filiere)}</b>, "
            f"au titre de l’année universitaire "
            f"<b>{escape(diplome.annee_obtention or '—')}</b>.",
            styles["paragraphe"],
        )
    )
    elements.append(Spacer(1, 14))
    lignes = [
        ["Diplôme obtenu", diplome.diplome or "—"],
        ["Filière", filiere],
        ["Moyenne", _nombre(diplome.moyenne) if diplome.moyenne is not None else "—"],
        ["Mention", diplome.mention or "—"],
        ["Année universitaire d'obtention", diplome.annee_obtention or "—"],
    ]
    tableau = Table(
        [
            [
                Paragraph(escape(libelle), styles["libelle"]),
                Paragraph(escape(str(valeur)), styles["valeur"]),
            ]
            for libelle, valeur in lignes
        ],
        colWidths=[7 * cm, 9 * cm],
    )
    tableau.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, GRIS_BORD),
                ("BACKGROUND", (0, 0), (0, -1), GRIS),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elements.append(tableau)
    elements.append(Spacer(1, 20))
    elements.append(
        Paragraph(
            "La présente attestation est délivrée à l’intéressé(e) pour servir "
            "et valoir ce que de droit.",
            styles["paragraphe"],
        )
    )
    elements.append(Spacer(1, 20))
    code = construire_code(
        {
            "m": diplome.matricule or "",
            "n": diplome.nom_complet or "",
            "s": diplome.diplome or "Diplôme",
            "a": diplome.annee_obtention or "",
            "e": 0,
            "v": float(diplome.moyenne or 0),
            "c": 0,
            "t": 0,
            "d": "DIPLOME",
            "g": datetime.now().date().isoformat(),
        }
    )
    url_qr = _url_verification(code, base_url)
    date_ligne = _date_signature(styles, _ville_signature(signataires))
    signature = _bloc_signature(styles, signataire, largeur=9 * cm)
    qr_cellule = Table(
        [
            [_qr_code(url_qr, 3.8)],
            [
                Paragraph(
                    "Scanner ce code pour vérifier l'authenticité de l'attestation "
                    "dans l'application CIAR-Mali.",
                    styles["qr_legende"],
                )
            ],
        ],
        colWidths=[8.0 * cm],
    )
    qr_cellule.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 1), (0, 1), 5),
            ]
        )
    )
    bloc_final = Table(
        [[qr_cellule, [date_ligne, Spacer(1, 6), signature]]],
        colWidths=[8.0 * cm, 8.8 * cm],
    )
    bloc_final.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    elements.append(KeepTogether([bloc_final]))

    tampon = BytesIO()
    doc = SimpleDocTemplate(
        tampon,
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.4 * cm,
        bottomMargin=1.3 * cm,
        title="Attestation de réussite de diplôme",
    )
    doc.build(elements, onFirstPage=_pied_de_page, onLaterPages=_pied_de_page)
    tampon.seek(0)
    return tampon, f"attestation_diplome_{diplome.matricule or 'diplome'}_{diplome.id}.pdf"


def generer_pdf_rapport_pedagogique(
    db: Session,
    annee: str,
    semestre_ids: list[int],
) -> tuple[BytesIO, str]:
    """Rapport pédagogique global pour des semestres sélectionnés d'une année.

    Pour chaque semestre, inclut la session normale (1) et la session de
    rattrapage (2), avec dates du semestre, synthèse, résultats par niveau,
    statistiques UE et ECUE.
    """
    from .notes_service import (
        calculer_semestre,
        inscriptions_du_semestre,
        precharger_donnees,
        statistiques_semestre,
    )

    semestres = (
        db.query(Semestre)
        .filter(Semestre.annee == annee, Semestre.id.in_(semestre_ids))
        .order_by(Semestre.date_debut, Semestre.id)
        .all()
    )
    if not semestres:
        raise ValueError("Aucun semestre trouvé pour les critères sélectionnés.")

    styles = _styles()
    styles["RapportSection"] = ParagraphStyle(
        "RapportSection",
        parent=styles["paragraphe"],
        fontSize=12,
        leading=15,
        textColor=BLEU,
        fontName="Helvetica-Bold",
        spaceBefore=8,
        spaceAfter=5,
    )
    styles["RapportSousSection"] = ParagraphStyle(
        "RapportSousSection",
        parent=styles["paragraphe"],
        fontSize=9.5,
        leading=12,
        textColor=colors.HexColor("#0f172a"),
        fontName="Helvetica-Bold",
        spaceBefore=5,
        spaceAfter=3,
    )
    styles["RapportPetit"] = ParagraphStyle(
        "RapportPetit",
        parent=styles["paragraphe"],
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor("#475569"),
    )

    elements = []
    noms_semestres = ", ".join(s.nom for s in semestres)
    _entete(
        elements,
        styles,
        "RAPPORT PÉDAGOGIQUE",
        f"Année universitaire {escape(annee)} · {escape(noms_semestres)} · Sessions 1 et 2",
        avec_ministere=False,
    )
    elements.append(
        Paragraph(
            "Ce rapport présente la synthèse pédagogique des semestres sélectionnés, "
            "en distinguant la session normale (session 1) et la session de rattrapage (session 2). "
            "Les indicateurs sont calculés à partir des résultats enregistrés dans CIAR-Mali.",
            styles["paragraphe"],
        )
    )
    elements.append(Spacer(1, 8))

    def cellule_entete(texte):
        return Paragraph(escape(str(texte)), styles["entete"])

    def cellule(texte, centre=False, gras=False):
        style = "cellule_centre" if centre else "cellule"
        valeur = escape(str(texte)) if texte is not None else "—"
        if gras:
            return Paragraph(f"<b>{valeur}</b>", styles[style])
        return Paragraph(valeur, styles[style])

    def style_tableau(lignes, largeurs, fonds=None):
        t = Table(lignes, colWidths=largeurs, repeatRows=1)
        st = [
            ("BACKGROUND", (0, 0), (-1, 0), BLEU),
            ("GRID", (0, 0), (-1, -1), 0.4, GRIS_BORD),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, GRIS]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]
        if fonds:
            st.extend(fonds)
        t.setStyle(TableStyle(st))
        return t

    # Vue d'ensemble
    elements.append(Paragraph("1. Vue d'ensemble", styles["RapportSection"]))
    vue = [[
        cellule_entete("Semestre"),
        cellule_entete("Dates"),
        cellule_entete("Session"),
        cellule_entete("Inscrits"),
        cellule_entete("Évalués"),
        cellule_entete("Admis"),
        cellule_entete("Taux réussite"),
        cellule_entete("Moyenne générale"),
    ]]
    details = []
    for semestre in semestres:
        dates = f"{_date_fr(semestre.date_debut)} - {_date_fr(semestre.date_fin)}"
        inscriptions = inscriptions_du_semestre(db, semestre.id)
        donnees = (
            precharger_donnees(db, [i.id for i in inscriptions], [semestre.id])
            if inscriptions
            else None
        )
        for session in (1, 2):
            # Recalculer avant les statistiques : celles-ci doivent lire des
            # résultats à jour, y compris pour le périmètre session 2.
            # Le préchargement est partagé : sans lui, le rapport enchaîne
            # plusieurs milliers de petites requêtes sur la base distante.
            resultats = calculer_semestre(
                db, semestre.id, session=session, donnees=donnees, commit=False
            )
            stats = statistiques_semestre(
                db, semestre.id, session=session, donnees=donnees
            )
            details.append((semestre, session, stats, resultats, dates))
            vue.append([
                cellule(semestre.nom),
                cellule(dates, centre=True),
                cellule(f"Session {session}", centre=True),
                cellule(stats.get("etudiants", 0), centre=True),
                cellule(stats.get("resultats_evalues", 0), centre=True),
                cellule(stats.get("admis", 0), centre=True),
                cellule(f"{_nombre(stats.get('taux_reussite', 0))} %", centre=True),
                cellule(f"{_nombre(stats.get('moyenne_generale', 0))} / 20", centre=True),
            ])
    # Les Calculs des sessions ont été faits avec `commit=False` pour partager
    # le même cache : on valide l'ensemble une seule fois ici.
    db.commit()
    elements.append(style_tableau(vue, [3.2*cm, 4.4*cm, 2.0*cm, 1.8*cm, 1.8*cm, 1.6*cm, 2.4*cm, 3.0*cm]))
    elements.append(Spacer(1, 10))

    # Détails
    elements.append(Paragraph("2. Détails par semestre et session", styles["RapportSection"]))
    for semestre, session, stats, resultats, dates in details:
        lib_session = "Session 1 (normale)" if session == 1 else "Session 2 (rattrapage)"
        elements.append(Paragraph(f"{escape(semestre.nom)} — {lib_session}", styles["RapportSousSection"]))
        elements.append(Paragraph(
            f"<b>Période :</b> {escape(dates)} · <b>Année :</b> {escape(semestre.annee)} · "
            f"<b>Inscrits :</b> {stats.get('etudiants', 0)} · "
            f"<b>Évalués :</b> {stats.get('resultats_evalues', 0)} · "
            f"<b>Admis :</b> {stats.get('admis', 0)} · "
            f"<b>Taux de réussite :</b> {_nombre(stats.get('taux_reussite', 0))} % · "
            f"<b>Moyenne générale :</b> {_nombre(stats.get('moyenne_generale', 0))} / 20",
            styles["RapportPetit"],
        ))

        # Synthèse
        mentions = stats.get("mentions") or {}
        mentions_txt = ", ".join(f"{k}: {v}" for k, v in sorted(mentions.items())) or "—"
        synth = [
            [cellule_entete("Indicateur"), cellule_entete("Valeur")],
            [cellule("Étudiants inscrits"), cellule(stats.get("etudiants", 0), centre=True)],
            [cellule("Résultats évalués"), cellule(stats.get("resultats_evalues", 0), centre=True)],
            [cellule("Admis"), cellule(stats.get("admis", 0), centre=True)],
            [cellule("En attente"), cellule(stats.get("en_attente", 0), centre=True)],
            [cellule("Taux de réussite"), cellule(f"{_nombre(stats.get('taux_reussite', 0))} %", centre=True)],
            [cellule("Moyenne générale"), cellule(f"{_nombre(stats.get('moyenne_generale', 0))} / 20", centre=True)],
            [cellule("Taux de saisie"), cellule(f"{_nombre(stats.get('taux_saisie', 0))} %", centre=True)],
            [cellule("Mentions"), cellule(mentions_txt)],
        ]
        elements.append(style_tableau(synth, [6.5*cm, 9.5*cm]))
        elements.append(Spacer(1, 4))

        # Résultats par niveau (les chiffres viennent des mêmes statistiques
        # que le tableau de bord, avec le filtre session 2 éligible uniquement).
        lignes_niv = [[cellule_entete(x) for x in ["Filière", "Niveau", "Effectif", "Évalués", "Admis", "En attente", "Taux réussite", "Moyenne", "Crédits moy."]]]
        for g in stats.get("par_niveau") or []:
            lignes_niv.append([
                cellule(g.get("filiere", "") or "—"),
                cellule(g.get("niveau", "")), cellule(g.get("effectif", 0), centre=True),
                cellule(g.get("evalues", 0), centre=True), cellule(g.get("admis", 0), centre=True),
                cellule(g.get("en_attente", 0), centre=True),
                cellule(f"{_nombre(g.get('taux_reussite', 0))} %", centre=True),
                cellule(f"{_nombre(g.get('moyenne', 0))} / 20", centre=True),
                cellule(_nombre(g.get("credits_moyens", 0)), centre=True),
            ])
        if len(lignes_niv) == 1:
            lignes_niv.append([cellule("Aucune donnée")] + [cellule("—", centre=True)] * 8)
        elements.append(
            Paragraph(f"Résultats par niveau — Session {session}", styles["RapportPetit"])
        )
        elements.append(style_tableau(lignes_niv, [2.2*cm, 4.0*cm, 1.3*cm, 1.3*cm, 1.3*cm, 1.6*cm, 1.8*cm, 1.9*cm, 1.8*cm]))
        elements.append(Spacer(1, 4))

        # UE
        lignes_ue = [[cellule_entete(x) for x in ["Code UE", "Intitulé UE", "Crédits", "Inscrits", "Moyenne", "Taux réussite"]]]
        for u in stats.get("ues") or []:
            lignes_ue.append([
                cellule(u.get("code", "")), cellule(u.get("nom", "")),
                cellule(u.get("credits", 0), centre=True), cellule(u.get("inscrits", 0), centre=True),
                cellule(f"{_nombre(u.get('moyenne', 0))} / 20", centre=True),
                cellule(f"{_nombre(u.get('taux_reussite', 0))} %", centre=True),
            ])
        if len(lignes_ue) == 1:
            lignes_ue.append([cellule("—"), cellule("Aucune donnée")] + [cellule("—", centre=True)] * 4)
        elements.append(Paragraph("Statistiques par UE", styles["RapportPetit"]))
        elements.append(style_tableau(lignes_ue, [2.2*cm, 8.5*cm, 1.6*cm, 1.8*cm, 2.5*cm, 2.6*cm]))
        elements.append(Spacer(1, 4))

        # ECUE (extrait)
        ecues = stats.get("ecues") or []
        lignes_ecue = [[cellule_entete(x) for x in ["UE", "Code ECUE", "Intitulé ECUE", "Inscrits", "Moyenne", "Taux réussite"]]]
        for e in ecues[:30]:
            lignes_ecue.append([
                cellule(e.get("ue_code", ""), centre=True), cellule(e.get("code", "")),
                cellule(e.get("nom", "")), cellule(e.get("inscrits", 0), centre=True),
                cellule(f"{_nombre(e.get('moyenne', 0))} / 20", centre=True),
                cellule(f"{_nombre(e.get('taux_reussite', 0))} %", centre=True),
            ])
        if len(ecues) > 30:
            lignes_ecue.append([cellule(""), cellule("…", centre=True), cellule(f"… {len(ecues) - 30} autre(s) ECUE(s)")] + [cellule("", centre=True)] * 3)
        if len(lignes_ecue) == 1:
            lignes_ecue.append([cellule("—", centre=True), cellule("—"), cellule("Aucune donnée")] + [cellule("—", centre=True)] * 3)
        elements.append(Paragraph("Statistiques par ECUE (extrait)", styles["RapportPetit"]))
        elements.append(style_tableau(lignes_ecue, [1.8*cm, 2.2*cm, 8.8*cm, 1.8*cm, 2.3*cm, 2.3*cm]))
        elements.append(Spacer(1, 10))

    elements.append(Spacer(1, 12))
    elements.append(Paragraph(
        f"Document généré le {_date_longue_fr(datetime.now())}.",
        styles["RapportPetit"],
    ))

    tampon = BytesIO()
    doc = SimpleDocTemplate(
        tampon,
        pagesize=landscape(A4),
        leftMargin=1.2 * cm,
        rightMargin=1.2 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.2 * cm,
        title=f"Rapport pédagogique {annee}",
        author="CIAR-Mali",
    )
    doc.build(elements, onFirstPage=_pied_de_page, onLaterPages=_pied_de_page)
    tampon.seek(0)
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", annee).strip("_") or "annee"
    return tampon, f"rapport_pedagogique_{slug}.pdf"


def _libelle_periode_charges(annee: str, parite: str | None) -> str:
    p = (parite or "").strip().lower()
    if p == "impairs":
        return f"des semestres impairs (1, 3, 5, 7, 9) de l'année universitaire {annee}"
    if p == "pairs":
        return f"des semestres pairs (2, 4, 6, 8, 10) de l'année universitaire {annee}"
    return f"de l'année universitaire {annee}"


def generer_pdf_attestation_charges(db: Session, detail: dict, annee: str, parite: str | None = None, base_url: str | None = None) -> tuple[BytesIO, str]:
    """Attestation des charges d'enseignement effectuees par un enseignant."""
    signataires = lire_signataires(db)
    signataire = signataires.get("attestation") or {}
    styles = _styles()
    elements = []

    nom_complet = detail.get("nom_complet") or f"{detail.get('prenom','')} {detail.get('nom','')}".strip()
    matricule = detail.get("matricule") or "-"
    grade = detail.get("grade") or "-"
    total = detail.get("heures_effectuees") or 0
    ecues = detail.get("ecues") or []
    nb_ecues = len([e for e in ecues if float(e.get("effectuees") or 0) > 0])
    periode_label = _libelle_periode_charges(str(annee), parite)
    code = construire_code(
        {
            "m": matricule,
            "n": nom_complet,
            "s": periode_label,
            "a": str(annee),
            "e": 0,
            "v": total,
            "c": nb_ecues,
            "t": nb_ecues,
            "d": "CHARGES",
            "g": datetime.now().date().isoformat(),
        }
    )
    url_qr = _url_verification(code, base_url)

    _entete(
        elements,
        styles,
        "ATTESTATION DE CHARGES D'ENSEIGNEMENT",
        f"Année universitaire {escape(str(annee))}",
        avec_ministere=False,
    )
    elements.append(Spacer(1, 16))

    fonction = signataire.get("fonction") or "Le Directeur Général"
    periode_libelle = _libelle_periode_charges(str(annee), parite)
    elements.append(
        Paragraph(
            f"<b>{escape(fonction)}</b> du Centre d'Intelligence Artificielle et de Robotique du Mali (CIAR-Mali), atteste que "
            f"<b>{escape(nom_complet)}</b>, matricule <b>{escape(matricule)}</b>, "
            f"grade <b>{escape(grade)}</b>, a effectué au titre "
            f"<b>{escape(periode_libelle)}</b> les charges d'enseignement suivantes :",
            styles["paragraphe"],
        )
    )
    elements.append(Spacer(1, 14))

    style_entete = ParagraphStyle("attch_entete", parent=styles["libelle"], fontName="Helvetica-Bold", fontSize=9, leading=10, textColor=colors.HexColor("#1E3A5F"), spaceBefore=0, spaceAfter=0)
    style_entete_c = ParagraphStyle("attch_entete_c", parent=style_entete, alignment=1)
    lignes = [[
        Paragraph("Code ECUE", style_entete),
        Paragraph("Intitulé de l'ECUE", style_entete),
        Paragraph("Semestre", style_entete_c),
        Paragraph("CM (h)", style_entete_c),
        Paragraph("TD (h)", style_entete_c),
        Paragraph("TP (h)", style_entete_c),
        Paragraph("Heures effectuées", style_entete_c),
    ]]
    total_cm = 0.0
    total_td = 0.0
    total_tp = 0.0
    for e in ecues:
        if float(e.get("effectuees") or 0) <= 0:
            continue
        cm_h = float(e.get("cm_effectuees") or 0)
        td_h = float(e.get("td_effectuees") or 0)
        tp_h = float(e.get("tp_effectuees") or 0)
        total_cm += cm_h
        total_td += td_h
        total_tp += tp_h
        lignes.append([
            e.get("code") or "-",
            e.get("nom") or "-",
            e.get("semestre") or "-",
            _nombre(cm_h),
            _nombre(td_h),
            _nombre(tp_h),
            _nombre(e.get("effectuees")),
        ])
    if len(lignes) == 1:
        lignes.append(["-", "Aucune heure effectuée enregistrée", "-", "0", "0", "0", "0"])
    lignes.append(["", "TOTAL", "", _nombre(total_cm), _nombre(total_td), _nombre(total_tp), _nombre(total)])

    tableau = Table(lignes, colWidths=[2.0 * cm, 5.8 * cm, 2.0 * cm, 1.4 * cm, 1.4 * cm, 1.4 * cm, 2.4 * cm], repeatRows=1)
    style = TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 0), (-1, 0), GRIS),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
        ("GRID", (0, 0), (-1, -1), 0.4, GRIS_BORD),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#F8FAFC")]),
        ("ALIGN", (3, 1), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#EEF2F7")),
        ("LINEABOVE", (0, -1), (-1, -1), 0.8, colors.HexColor("#94A3B8")),
    ])
    tableau.setStyle(style)
    elements.append(tableau)
    elements.append(Spacer(1, 18))

    elements.append(
        Paragraph(
            f"Volume horaire total effectué : <b>{escape(_nombre(total))} heure(s)</b>.",
            styles["paragraphe"],
        )
    )
    elements.append(Spacer(1, 10))
    elements.append(
        Paragraph(
            "La présente attestation est délivrée à l'intéressé(e) pour servir et valoir ce que de droit.",
            styles["paragraphe"],
        )
    )
    elements.append(Spacer(1, 20))
    date_ligne = _date_signature(styles, _ville_signature(signataires))
    signature = _bloc_signature(styles, signataire, largeur=9 * cm)
    qr_cellule = Table(
        [
            [_qr_code(url_qr, 3.8)],
            [
                Paragraph(
                    "Scanner ce code pour vérifier l'authenticité de l'attestation "
                    "dans l'application CIAR-Mali.",
                    styles["qr_legende"],
                )
            ],
        ],
        colWidths=[8.0 * cm],
    )
    qr_cellule.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 1), (0, 1), 5),
            ]
        )
    )
    bloc_final = Table(
        [[qr_cellule, [date_ligne, Spacer(1, 6), signature]]],
        colWidths=[8.0 * cm, 8.8 * cm],
    )
    bloc_final.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    elements.append(KeepTogether([bloc_final]))

    tampon = BytesIO()
    doc = SimpleDocTemplate(
        tampon,
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.5 * cm,
        title=f"Attestation charges d'enseignement {nom_complet}",
        author="CIAR-Mali",
    )
    doc.build(elements, onFirstPage=_pied_de_page, onLaterPages=_pied_de_page)
    tampon.seek(0)
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", nom_complet).strip("_") or "enseignant"
    an_slug = re.sub(r"[^A-Za-z0-9_-]+", "_", str(annee)).strip("_") or "annee"
    return tampon, f"attestation_charges_{slug}_{an_slug}.pdf"


def generer_docx_attestation_charges(db: Session, detail: dict, annee: str, parite: str | None = None) -> tuple[BytesIO, str]:
    """Attestation Word des charges d enseignement effectuees (admin/gestionnaire)."""
    from docx import Document
    from docx.shared import Cm, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.table import WD_TABLE_ALIGNMENT

    signataires = lire_signataires(db)
    signataire = signataires.get("attestation") or {}
    nom_complet = detail.get("nom_complet") or f"{detail.get('prenom','')} {detail.get('nom','')}".strip()
    matricule = detail.get("matricule") or "-"
    grade = detail.get("grade") or "-"
    total = detail.get("heures_effectuees") or 0
    ecues = detail.get("ecues") or []
    fonction = signataire.get("fonction") or "Le Directeur Général"
    lieu = signataire.get("lieu_signature") or _ville_signature(signataires) or "Bamako"

    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(2)
    section.right_margin = Cm(2)
    section.top_margin = Cm(2)
    section.bottom_margin = Cm(2)

    def add_run(p, text, bold=False, size=11, italic=False, color=None):
        r = p.add_run(text)
        r.bold = bold
        r.italic = italic
        r.font.size = Pt(size)
        r.font.name = "Times New Roman"
        if color:
            r.font.color.rgb = color
        return r

    def set_para(p, text, size=11, bold=False, italic=False, align=None, color=None, space_before=0, space_after=6):
        p.alignment = align
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(space_after)
        add_run(p, text, bold=bold, size=size, italic=italic, color=color)
        return p

    set_para(doc.add_paragraph(), "CENTRE D'INTELLIGENCE ARTIFICIELLE ET DE ROBOTIQUE DU MALI", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, color=RGBColor(0x1E,0x3A,0x5F), space_after=2)
    set_para(doc.add_paragraph(), "CIAR-Mali", size=10, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, color=RGBColor(0x47,0x55,0x69), space_after=10)
    set_para(doc.add_paragraph(), "ATTESTATION DE CHARGES D'ENSEIGNEMENT", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, color=RGBColor(0x1E,0x3A,0x5F), space_before=6, space_after=2)
    set_para(doc.add_paragraph(), f"Année universitaire {annee}", size=10, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, color=RGBColor(0x47,0x55,0x69), space_after=12)

    periode_libelle = _libelle_periode_charges(str(annee), parite)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(10)
    add_run(p, fonction, bold=True)
    add_run(p, " du Centre d'Intelligence Artificielle et de Robotique du Mali (CIAR-Mali), atteste que ")
    add_run(p, nom_complet, bold=True)
    add_run(p, ", matricule ")
    add_run(p, matricule, bold=True)
    add_run(p, ", grade ")
    add_run(p, grade, bold=True)
    add_run(p, ", a effectué au titre ")
    add_run(p, periode_libelle, bold=True)
    add_run(p, " les charges d'enseignement suivantes :")

    headers = ["Code ECUE", "Intitulé de l'ECUE", "Semestre", "CM (h)", "TD (h)", "TP (h)", "Heures effectuées"]
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Light List Accent 1"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr_cells = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr_cells[i].text = h
        for para in hdr_cells[i].paragraphs:
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in para.runs:
                run.bold = True
                run.font.size = Pt(9)
                run.font.name = "Times New Roman"

    total_cm = total_td = total_tp = 0.0
    lignes_data = []
    for e in ecues:
        if float(e.get("effectuees") or 0) <= 0:
            continue
        cm_h = float(e.get("cm_effectuees") or 0)
        td_h = float(e.get("td_effectuees") or 0)
        tp_h = float(e.get("tp_effectuees") or 0)
        total_cm += cm_h; total_td += td_h; total_tp += tp_h
        lignes_data.append([e.get("code") or "-", e.get("nom") or "-", e.get("semestre") or "-", _nombre(cm_h), _nombre(td_h), _nombre(tp_h), _nombre(e.get("effectuees"))])
    if not lignes_data:
        lignes_data.append(["-", "Aucune heure effectuée enregistrée", "-", "0", "0", "0", "0"])
    for row in lignes_data:
        row_cells = table.add_row().cells
        for i, val in enumerate(row):
            row_cells[i].text = str(val)
            for para in row_cells[i].paragraphs:
                para.alignment = WD_ALIGN_PARAGRAPH.CENTER if i >= 2 else WD_ALIGN_PARAGRAPH.LEFT
                for run in para.runs:
                    run.font.size = Pt(9)
                    run.font.name = "Times New Roman"

    total_row = table.add_row().cells
    vals = ["", "TOTAL", "", _nombre(total_cm), _nombre(total_td), _nombre(total_tp), _nombre(total)]
    for i, val in enumerate(vals):
        total_row[i].text = str(val)
        for para in total_row[i].paragraphs:
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER if i >= 2 else WD_ALIGN_PARAGRAPH.LEFT
            for run in para.runs:
                run.bold = True
                run.font.size = Pt(9)
                run.font.name = "Times New Roman"

    doc.add_paragraph()
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    add_run(p, "Volume horaire total effectué : ")
    add_run(p, f"{_nombre(total)} heure(s)", bold=True)
    add_run(p, ".")

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(18)
    add_run(p, "La présente attestation est délivrée à l'intéressé(e) pour servir et valoir ce que de droit.")

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.space_after = Pt(24)
    add_run(p, f"Fait à {lieu}, le {_date_longue_fr(datetime.now())}")

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.space_after = Pt(2)
    add_run(p, fonction, bold=True)
    nom_sig = signataire.get("nom") or ""
    if nom_sig:
        p2 = doc.add_paragraph()
        p2.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        add_run(p2, nom_sig, bold=True)

    tampon = BytesIO()
    doc.save(tampon)
    tampon.seek(0)
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", nom_complet).strip("_") or "enseignant"
    an_slug = re.sub(r"[^A-Za-z0-9_-]+", "_", str(annee)).strip("_") or "annee"
    return tampon, f"attestation_charges_{slug}_{an_slug}.docx"


def _semaine_dans_semestre(
    semestre: Semestre, lundi_reference, semaine_defaut: int
) -> int:
    """Semaine locale d'un semestre recouvrant la semaine civile affichée."""
    total = max(1, int(semestre.semaines or 1))
    if lundi_reference is None or not semestre.date_debut:
        return max(1, min(max(1, semaine_defaut), total))
    decalage = (lundi_reference - semestre.date_debut).days
    return max(1, min(decalage // 7 + 1, total))


JOURS_EMARGEMENT = (
    "Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi",
)


def _periode_semaine_emargement(lundi, samedi) -> str:
    """Période lundi → samedi, dans le même format que les emplois du temps."""
    if not lundi or not samedi:
        return ""
    if lundi.year == samedi.year and lundi.month == samedi.month:
        return f"du {lundi.day} au {samedi.day} {MOIS_FR[samedi.month - 1]} {samedi.year}"
    if lundi.year == samedi.year:
        return (
            f"du {lundi.day} {MOIS_FR[lundi.month - 1]} au "
            f"{samedi.day} {MOIS_FR[samedi.month - 1]} {samedi.year}"
        )
    return (
        f"du {lundi.day} {MOIS_FR[lundi.month - 1]} {lundi.year} au "
        f"{samedi.day} {MOIS_FR[samedi.month - 1]} {samedi.year}"
    )


def generer_pdf_emargement_enseignants(
    db: Session,
    ids_semestres: list[int],
    semaine: int,
    reference_id: int | None = None,
    filiere: str | None = None,
    niveau: str | None = None,
    type_cible: str = "global",
    cible_id: int | None = None,
) -> tuple[BytesIO, str]:
    """Fiche d'émargement des enseignants programmés sur une semaine.

    Les séances sont restreintes au filtre actif de l'emploi du temps
    (``type_cible`` / ``cible_id``), comme sur l'écran. Les paramètres
    ``filiere`` et ``niveau`` (sélection de l'écran) sont affichés en haut du
    tableau. Une ligne d'émargement par créneau, avec l'identité de
    l'enseignant fusionnée sur les colonnes communes.
    """
    semestres = (
        db.query(Semestre).filter(Semestre.id.in_(ids_semestres)).all()
        if ids_semestres
        else []
    )
    if not semestres:
        raise ValueError("Semestre introuvable")
    par_id = {semestre.id: semestre for semestre in semestres}
    reference = par_id.get(reference_id) if reference_id else None
    lundi_reference = None
    if reference and reference.date_debut:
        lundi_reference = reference.date_debut + timedelta(
            days=(max(1, semaine) - 1) * 7
        )
    lundi_affiche = lundi_reference
    if lundi_affiche is None:
        for semestre in semestres:
            if semestre.date_debut:
                lundi_affiche = semestre.date_debut + timedelta(
                    days=(max(1, semaine) - 1) * 7
                )
                break
    samedi_affiche = lundi_affiche + timedelta(days=5) if lundi_affiche else None
    periode_semaine = _periode_semaine_emargement(lundi_affiche, samedi_affiche)
    semaines_locales = {
        semestre.id: _semaine_dans_semestre(semestre, lundi_reference, semaine)
        for semestre in semestres
    }

    seances = (
        db.query(Seance)
        .options(
            selectinload(Seance.enseignant),
            selectinload(Seance.creneau),
            selectinload(Seance.groupes).selectinload(Groupe.niveau).selectinload(Niveau.filiere),
            selectinload(Seance.ecue).selectinload(ECUE.ue).selectinload(UE.niveau).selectinload(Niveau.filiere),
            selectinload(Seance.ecue).selectinload(ECUE.ue).selectinload(UE.niveaux).selectinload(Niveau.filiere),
        )
        .filter(
            Seance.semestre_id.in_(ids_semestres),
            Seance.statut != "annulee",
        )
        .all()
    )
    seances = [
        seance
        for seance in seances
        if seance.semaine == semaines_locales.get(seance.semestre_id)
    ]

    # Même filtrage que le tableau de bord : par niveau (groupes du niveau),
    # groupe, enseignant ou salle. En vue globale, toutes les séances restent.
    if cible_id is not None:
        if type_cible == "niveau":
            seances = [
                seance
                for seance in seances
                if any(groupe.niveau_id == cible_id for groupe in seance.groupes)
            ]
        elif type_cible == "groupe":
            seances = [
                seance
                for seance in seances
                if any(groupe.id == cible_id for groupe in seance.groupes)
            ]
        elif type_cible == "enseignant":
            seances = [
                seance for seance in seances if seance.enseignant_id == cible_id
            ]
        elif type_cible == "salle":
            seances = [seance for seance in seances if seance.salle_id == cible_id]

    def _ordre_creneau(libelle: str) -> tuple[int, str]:
        return (
            next(
                (
                    index
                    for index, nom in enumerate(JOURS_EMARGEMENT)
                    if libelle.startswith(nom)
                ),
                len(JOURS_EMARGEMENT),
            ),
            libelle,
        )

    par_enseignant: dict[int, dict] = {}
    for seance in seances:
        enseignant: Enseignant | None = seance.enseignant
        if enseignant is None:
            continue
        ligne = par_enseignant.setdefault(
            enseignant.id,
            {
                "matricule": enseignant.matricule or "",
                "prenom": enseignant.prenom or "",
                "nom": enseignant.nom or "",
                "ecues": {},  # libellé ECUE -> [créneaux]
            },
        )
        ecue = seance.ecue
        libelle_ecue = (
            f"{ecue.code or ''} — {ecue.nom or ''}".strip(" —") if ecue else ""
        )
        if not libelle_ecue:
            libelle_ecue = "—"
        bloc = ligne["ecues"].setdefault(
            libelle_ecue, {"creneaux": [], "types": [], "groupes": []}
        )
        creneaux = bloc["creneaux"]

        type_seance = (seance.type_seance or "").strip()
        if type_seance and type_seance not in bloc["types"]:
            bloc["types"].append(type_seance)
        for groupe in seance.groupes or []:
            nom_groupe = (groupe.nom or "").strip()
            if nom_groupe and nom_groupe not in bloc["groupes"]:
                bloc["groupes"].append(nom_groupe)

        creneau = seance.creneau
        if creneau:
            libelle_creneau = (
                f"{JOURS_EMARGEMENT[creneau.jour] if 0 <= creneau.jour < len(JOURS_EMARGEMENT) else creneau.jour} "
                f"{creneau.debut or ''}-{creneau.fin or ''}"
            ).strip()
            if libelle_creneau and libelle_creneau not in creneaux:
                creneaux.append(libelle_creneau)
        elif not creneaux:
            creneaux.append("")

    lignes = sorted(
        par_enseignant.values(),
        key=lambda ligne: (
            ligne["nom"].casefold(),
            ligne["prenom"].casefold(),
            ligne["matricule"],
        ),
    )
    for ligne in lignes:
        blocs = []
        for libelle_ecue, details in ligne.pop("ecues").items():
            creneaux = sorted(details["creneaux"], key=_ordre_creneau)
            meta = details["types"] + details["groupes"]
            libelle = libelle_ecue
            if meta:
                libelle = f"{libelle_ecue} ({', '.join(meta)})"
            blocs.append({"ecue": libelle, "creneaux": creneaux or [""]})
        ligne["blocs"] = blocs

    annees: list[str] = []
    libelles_semaines: list[str] = []
    for semestre in semestres:
        if semestre.annee and semestre.annee not in annees:
            annees.append(semestre.annee)
        libelle = (
            f"{semestre.nom} — {semestre.annee} — "
            f"Semaine {semaines_locales[semestre.id]}"
        )
        if libelle not in libelles_semaines:
            libelles_semaines.append(libelle)

    styles = _styles()
    uni_ens = ParagraphStyle(
        "uni_ens", parent=styles["universite"], fontSize=10.5, leading=13,
        alignment=1, spaceAfter=2,
    )
    dep_ens = ParagraphStyle(
        "dep_ens", parent=styles["departement"], fontSize=10, leading=12,
        alignment=1, spaceAfter=2, textColor=colors.HexColor("#334155"),
    )
    periode_ens = ParagraphStyle(
        "periode_ens", parent=getSampleStyleSheet()["Normal"],
        fontName="Helvetica-Bold", fontSize=11, leading=14,
        alignment=1, textColor=TEXTE, spaceAfter=3,
    )
    mini_ens = ParagraphStyle(
        "mini_ens", parent=getSampleStyleSheet()["Normal"],
        fontName="Helvetica-Bold", fontSize=9.5, leading=12,
        alignment=1, textColor=colors.HexColor("#334155"),
        spaceAfter=1,
    )
    entete_colonne = ParagraphStyle(
        "entete_colonne_ens", parent=styles["cellule_centre"],
        fontName="Helvetica-Bold", textColor=BLEU,
    )

    tampon = BytesIO()
    doc = SimpleDocTemplate(
        tampon,
        pagesize=landscape(A4),
        leftMargin=1.0 * cm,
        rightMargin=1.0 * cm,
        topMargin=0.9 * cm,
        bottomMargin=1.0 * cm,
        title="Fiche d'émargement des enseignants",
    )
    elements = []
    if LOGO_CIAR.exists():
        largeur = 2.6 * cm
        logo = Image(
            str(LOGO_CIAR), width=largeur, height=largeur * 337 / 540
        )
        logo.hAlign = "CENTER"
        elements.append(logo)
    elements.extend([
        Paragraph(
            escape(
                "Centre d'Intelligence Artificielle et de Robotique du Mali "
                "(CIAR-Mali)"
            ),
            uni_ens,
        ),
        Paragraph(escape("Département de la Formation"), dep_ens),
        Spacer(1, 6),
        Paragraph("FICHE D'ÉMARGEMENT — ENSEIGNANTS", styles["titre"]),
        Paragraph(
            escape(
                f"Semaine {semaine}"
                + (f" : {periode_semaine}" if periode_semaine else "")
                + (f" — Année universitaire {' · '.join(annees)}" if annees else "")
            ),
            periode_ens,
        ),
        Paragraph(
            escape(" ; ".join(libelles_semaines)),
            mini_ens,
        ),
    ])
    selections = [
        texte
        for texte in (
            f"Filière : {filiere}" if filiere else "",
            f"Niveau : {niveau}" if niveau else "",
        )
        if texte
    ]
    if selections:
        elements.append(
            Paragraph(escape("  |  ".join(selections)), mini_ens)
        )
    elements.extend([
        Spacer(1, 0.25 * cm),
    ])

    entetes = [
        "N°", "Matricule", "Prénom", "Nom", "ECUE", "Créneau", "Emargement",
    ]
    data = [[Paragraph(f"<b>{e}</b>", entete_colonne) for e in entetes]]
    fusions = []
    couleurs = []
    lignes_separateur_ecue = []
    numero_ligne = 1
    for index, ligne in enumerate(lignes, start=1):
        blocs = ligne["blocs"] or [{"ecue": "", "creneaux": [""]}]
        debut_enseignant = numero_ligne
        for indice_bloc, bloc in enumerate(blocs):
            creneaux = bloc["creneaux"] or [""]
            debut_bloc = numero_ligne
            for position, creneau in enumerate(creneaux):
                premiere_ligne_enseignant = numero_ligne == debut_enseignant
                data.append([
                    Paragraph(str(index) if premiere_ligne_enseignant else "", styles["cellule_centre"]),
                    Paragraph(escape(ligne["matricule"]) if premiere_ligne_enseignant else "", styles["cellule"]),
                    Paragraph(escape(ligne["prenom"]) if premiere_ligne_enseignant else "", styles["cellule"]),
                    Paragraph(escape(ligne["nom"]) if premiere_ligne_enseignant else "", styles["cellule"]),
                    Paragraph(
                        escape(bloc["ecue"]) if position == 0 else "",
                        styles["cellule_centre"],
                    ),
                    Paragraph(escape(creneau), styles["cellule"]),
                    Paragraph("&nbsp;", styles["cellule"]),
                ])
                couleurs.append(
                    colors.white if index % 2 else colors.HexColor("#f8fafc")
                )
                numero_ligne += 1
            fin_bloc = numero_ligne - 1
            if fin_bloc > debut_bloc:
                # L'ECUE est centré et occupe toutes les lignes de ses créneaux.
                fusions.append(("SPAN", (4, debut_bloc), (4, fin_bloc)))
            if indice_bloc < len(blocs) - 1:
                # Séparateur continu sous le dernier créneau de l'ECUE.
                lignes_separateur_ecue.append(fin_bloc)
        fin_enseignant = numero_ligne - 1
        if fin_enseignant > debut_enseignant:
            # Identité de l'enseignant fusionnée sur tous ses créneaux.
            for colonne in range(4):
                fusions.append(("SPAN", (colonne, debut_enseignant), (colonne, fin_enseignant)))
    if len(data) == 1:
        data.append(
            [Paragraph("—", styles["cellule_centre"])]
            + [Paragraph("Aucun enseignant programmé", styles["cellule"])]
            + [Paragraph("", styles["cellule"])] * 5
        )
        couleurs.append(colors.white)

    table = Table(
        data,
        repeatRows=1,
        colWidths=[
            0.8 * cm, 2.8 * cm, 2.5 * cm, 2.5 * cm,
            8.5 * cm, 4.2 * cm, 5.0 * cm,
        ],
    )
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbe3ef")),
        ("TEXTCOLOR", (0, 0), (-1, 0), BLEU),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#94a3b8")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("MINROWHEIGHT", (0, 1), (-1, -1), 0.6 * cm),
    ]
    style.extend(fusions)
    style.extend(
        ("BACKGROUND", (0, position), (-1, position), couleur)
        for position, couleur in enumerate(couleurs, start=1)
    )
    # Pas de ligne horizontale à l'intérieur d'un ECUE fusionné (sinon la
    # cellule ECUE serait coupée entre ses créneaux). La séparation entre ECUE
    # différents reste visible (ligne de grille / renfort ci-dessous).
    for debut, fin in (
        (cmd[1][1], cmd[2][1])
        for cmd in fusions
        if cmd[0] == "SPAN" and cmd[1][0] == 4
    ):
        for ligne in range(debut, fin):
            couleur = couleurs[ligne - 1] if 0 < ligne <= len(couleurs) else colors.white
            style.append(("LINEBELOW", (4, ligne), (4, ligne), 0.5, couleur))
    style.extend(
        ("LINEBELOW", (4, ligne), (4, ligne), 0.75, colors.HexColor("#64748b"))
        for ligne in lignes_separateur_ecue
    )
    table.setStyle(TableStyle(style))
    elements.append(table)
    elements.append(Spacer(1, 0.35 * cm))
    elements.append(Paragraph(
        f"<i>Nombre d'enseignants : {len(lignes)}</i>",
        styles["cellule"],
    ))
    doc.build(elements, onFirstPage=_pied_de_page, onLaterPages=_pied_de_page)
    tampon.seek(0)
    nom = f"emargement_enseignants_semaine_{semaine}.pdf"
    return tampon, nom



def generer_pdf_fiche_emargement(
    *,
    etudiants: list[dict],
    etablissement: str,
    departement: str,
    titre: str,
    sous_titre: str,
    filtre_ligne: str,
    type_fiche: str,
) -> BytesIO:
    """Fiche d'émargement (liste d'étudiants à signer) en PDF."""
    tampon = BytesIO()
    doc = SimpleDocTemplate(
        tampon,
        pagesize=A4,
        leftMargin=1.2 * cm,
        rightMargin=1.2 * cm,
        topMargin=1.0 * cm,
        bottomMargin=1.2 * cm,
    )
    styles = _styles()
    uni_em = ParagraphStyle("uni_em", parent=styles["universite"], fontSize=10.5, leading=13, alignment=1, spaceAfter=2)
    dep_em = ParagraphStyle("dep_em", parent=styles["departement"], fontSize=10, leading=12, alignment=1, spaceAfter=2, textColor=colors.HexColor("#334155"))
    mini_em = ParagraphStyle("mini_em", parent=getSampleStyleSheet()["Normal"], fontSize=7.2, leading=9, alignment=1, textColor=colors.HexColor("#475569"), spaceAfter=1)
    entete_colonne = ParagraphStyle(
        "entete_colonne_em",
        parent=styles["cellule_centre"],
        fontName="Helvetica-Bold",
        textColor=BLEU,
    )
    elements = []
    if LOGO_CIAR.exists():
        largeur = 2.6 * cm
        hauteur = largeur * 337 / 540
        logo = Image(str(LOGO_CIAR), width=largeur, height=hauteur)
        logo.hAlign = "CENTER"
        elements.append(logo)
    elements.extend([
        Paragraph(escape(etablissement or "Centre d'Intelligence Artificielle et de Robotique du Mali (CIAR-Mali)"), uni_em),
        Paragraph(escape(departement or "Département de la Formation"), dep_em),
        Spacer(1, 6),
        Paragraph(escape(titre), styles["titre"]),
        Paragraph(escape(sous_titre), styles["sous_titre"]),
    ])
    if filtre_ligne:
        elements.append(Paragraph(escape(filtre_ligne), mini_em))
    elements.append(Spacer(1, 0.25 * cm))

    entetes = ["N°", "Matricule", "Prénom", "Nom", "Date de naissance", "Lieu de naissance", "Émargement"]
    data = [[Paragraph(f"<b>{e}</b>", entete_colonne) for e in entetes]]
    for i, etu in enumerate(etudiants, start=1):
        data.append([
            Paragraph(str(i), styles["cellule_centre"]),
            Paragraph(escape(str(etu.get("matricule") or "")), styles["cellule"]),
            Paragraph(escape(str(etu.get("prenom") or "")), styles["cellule"]),
            Paragraph(escape(str(etu.get("nom") or "")), styles["cellule"]),
            Paragraph(escape(str(etu.get("date_naissance") or "")), styles["cellule_centre"]),
            Paragraph(escape(str(etu.get("lieu_naissance") or "")), styles["cellule"]),
            Paragraph("&nbsp;", styles["cellule"]),
        ])
    if len(data) == 1:
        data.append([Paragraph("—", styles["cellule_centre"])] + [Paragraph("Aucun étudiant", styles["cellule"])] + [Paragraph("", styles["cellule"])] * 5)

    table = Table(
        data,
        repeatRows=1,
        colWidths=[0.9 * cm, 2.4 * cm, 3.0 * cm, 3.0 * cm, 2.4 * cm, 3.5 * cm, 3.8 * cm],
    )
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbe3ef")),
        ("TEXTCOLOR", (0, 0), (-1, 0), BLEU),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#94a3b8")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("MINROWHEIGHT", (0, 1), (-1, -1), 0.65 * cm),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 0.35 * cm))
    elements.append(Paragraph(
        f"<i>Nombre d'étudiants : {len(etudiants)} &nbsp;|&nbsp; Type : {escape(type_fiche)}</i>",
        styles["cellule"],
    ))
    doc.build(elements, onFirstPage=_pied_de_page, onLaterPages=_pied_de_page)
    tampon.seek(0)
    return tampon
