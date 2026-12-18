"""Genere le guide utilisateur du profil etudiant CIAR-Mali (PDF).

Les captures sont celles du dossier ``captures-guide-etudiant``.
Compte de demonstration local utilise pour les captures : aucun secret dans le PDF.
"""
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

RACINE = Path(__file__).resolve().parent
CAPTURES = RACINE / "captures-guide-etudiant"
LOGO = RACINE.parent / "frontend" / "logo_ciar.png"
SORTIE = RACINE / "guide-utilisateur-etudiant-v1.0.pdf"

BLEU = colors.HexColor("#0B3D91")
BLEU2 = colors.HexColor("#1F5FA8")
BLEU_CLAIR = colors.HexColor("#EEF4FB")
GRIS = colors.HexColor("#555555")
INFO_BG = colors.HexColor("#EAF4FF")
INFO_BD = colors.HexColor("#2E86C1")
WARN_BG = colors.HexColor("#FFF4E5")
WARN_BD = colors.HexColor("#E67E22")
VERT_BG = colors.HexColor("#EAF7EE")
VERT_BD = colors.HexColor("#27AE60")

styles = getSampleStyleSheet()


def style(nom, base="Normal", **kw):
    styles.add(ParagraphStyle(nom, parent=styles[base], **kw))


style("CoverTitle", base="Title", fontSize=23, leading=29, textColor=BLEU, alignment=TA_CENTER, spaceAfter=10)
style("CoverSub", fontSize=12.5, leading=17, textColor=BLEU2, alignment=TA_CENTER, spaceAfter=7)
style("CoverMeta", fontSize=10, leading=14, textColor=GRIS, alignment=TA_CENTER, spaceAfter=4)
style("Section", base="Heading2", fontSize=15, leading=20, textColor=BLEU, spaceBefore=14, spaceAfter=8)
style("Sub", base="Heading3", fontSize=11.5, leading=15, textColor=BLEU2, spaceBefore=8, spaceAfter=5)
style("Body", fontSize=9.5, leading=13, spaceAfter=5, alignment=TA_JUSTIFY)
style("BodyL", fontSize=9.5, leading=13, spaceAfter=5)
style("Small", fontSize=8.2, leading=11, textColor=GRIS, alignment=TA_CENTER, spaceBefore=3, spaceAfter=9)
style("Cell", fontSize=8.5, leading=11)
style("CellH", fontSize=8.5, leading=11, textColor=colors.white, fontName="Helvetica-Bold")
style("Toc", fontSize=9.5, leading=14, leftIndent=10, spaceAfter=2)

story = []


def H(t):
    story.append(Paragraph(t, styles["Section"]))


def H2(t):
    story.append(Paragraph(t, styles["Sub"]))


def B(t):
    story.append(Paragraph(t, styles["Body"]))


def sp(h=0.2):
    story.append(Spacer(1, h * cm))


def bullets(items):
    story.append(ListFlowable([ListItem(Paragraph(i, styles["BodyL"]), leftIndent=8) for i in items],
                              bulletType="bullet", leftIndent=6, bulletFontSize=8, spaceBefore=2, spaceAfter=6))


def box(titre, texte, fond, bordure):
    t = Table([[Paragraph(f"<b>{titre}</b><br/>{texte}", styles["BodyL"])]], colWidths=[17 * cm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), fond), ("BOX", (0, 0), (-1, -1), 1, bordure),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                           ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    story.append(t)
    sp(0.2)


def info(t):
    box("Information", t, INFO_BG, INFO_BD)


def warn(t):
    box("Attention", t, WARN_BG, WARN_BD)


def tip(t):
    box("Astuce", t, VERT_BG, VERT_BD)


def tbl(headers, rows, colWidths=None):
    data = [[Paragraph(h, styles["CellH"]) for h in headers]]
    for row in rows:
        data.append([Paragraph(str(c), styles["Cell"]) for c in row])
    t = Table(data, colWidths=colWidths, repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), BLEU2),
                           ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BLEU_CLAIR]),
                           ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#C9D6E3")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("PADDING", (0, 0), (-1, -1), 5)]))
    story.append(t)
    sp(0.25)


def capture(nom, legende, largeur=16.4):
    chemin = CAPTURES / nom
    if not chemin.exists():
        return
    with PILImage.open(chemin) as image:
        w, h = image.size
    hauteur = largeur * h / w
    story.append(KeepTogether([Image(str(chemin), width=largeur * cm, height=hauteur * cm),
                               Paragraph(legende, styles["Small"])]))


def page_cover(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GRIS)
    canvas.drawCentredString(A4[0] / 2, 1.2 * cm, "Document confidentiel - usage interne CIAR-Mali")
    canvas.restoreState()


def page_suivantes(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor("#D6E2F0"))
    canvas.setLineWidth(0.5)
    canvas.line(1.8 * cm, A4[1] - 1.35 * cm, A4[0] - 1.8 * cm, A4[1] - 1.35 * cm)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GRIS)
    canvas.drawString(1.8 * cm, A4[1] - 1.15 * cm, "CIAR-Mali - Guide utilisateur etudiant - v1.0")
    canvas.drawRightString(A4[0] - 1.8 * cm, 1.1 * cm, f"Page {canvas.getPageNumber()}")
    canvas.drawString(1.8 * cm, 1.1 * cm, "Decembre 2026")
    canvas.restoreState()


story.append(Spacer(1, 0.8 * cm))
story.append(Image(str(LOGO), width=7.0 * cm))
story.append(Spacer(1, 0.25 * cm))
story.append(Paragraph("CIAR-Mali", styles["CoverSub"]))
story.append(Paragraph("GUIDE UTILISATEUR<br/>PROFIL ETUDIANT", styles["CoverTitle"]))
story.append(Paragraph("Emploi du temps, releve de notes, absences et messagerie", styles["CoverSub"]))
story.append(Spacer(1, 0.3 * cm))
story.append(HRFlowable(width="60%", thickness=1.2, color=BLEU2, spaceBefore=8, spaceAfter=16, hAlign="CENTER"))
story.append(Paragraph("Version 1.0  -  Decembre 2026", styles["CoverMeta"]))
story.append(Paragraph("Production : https://ciar-mali.onrender.com/app/", styles["CoverMeta"]))
story.append(Paragraph("FastAPI + Flutter Web + MySQL / PostgreSQL", styles["CoverMeta"]))
story.append(Spacer(1, 0.6 * cm))
info(
    "Les captures d'ecran ont ete realisees avec un compte <b>etudiant</b> de demonstration "
    "cree localement. Ce compte n'est pas deploye en production. Aucun identifiant ni mot de "
    "passe n'est consigne dans ce document."
)
story.append(PageBreak())

H("Sommaire")
for ligne in [
    "1. presentation du profil etudiant",
    "2. connexion et prise en main",
    "3. emploi du temps",
    "4. mon releve de notes",
    "5. absences",
    "6. messagerie",
    "7. bonnes pratiques et depannage",
]:
    story.append(Paragraph(ligne, styles["Toc"]))
story.append(PageBreak())

H("1. presentation du profil etudiant")
B(
    "Le profil <b>etudiant</b> permet de consulter son emploi du temps, ses releves de notes, "
    "ses absences et les messages envoyes par l'administration. Il s'agit d'un espace de consultation : "
    "l'etudiant ne modifie pas les donnees pedagogiques."
)
info(
    "Dans l'application, ce profil correspond au role <b>Lecteur</b> associe a un compte etudiant. "
    "Les informations affichees sont limitees a l'etudiant connecte (son groupe, son niveau, ses inscriptions)."
)

H2("1.1 Modules accessibles")
tbl(
    ["Section du menu", "Module", "Usage"],
    [
        ["PILOTAGE", "Emploi du temps", "Consulter la grille hebdomadaire de son groupe/niveau"],
        ["Mon espace", "Mon releve de notes", "Consulter ses releves de notes officiels par annee et semestre"],
        ["Mon espace", "Absences", "Consulter les absences declarees par les enseignants"],
        ["MESSAGERIE", "Messages", "Lire les notifications de l'administration"],
        ["En-tete", "Mon compte", "Changer de mot de passe, se deconnecter"],
    ],
    colWidths=[3.2 * cm, 4.8 * cm, 9.0 * cm],
)
warn(
    "Le profil etudiant n'a pas acces a la saisie des notes, aux deliberations, aux documents "
    "administratifs ni a la gestion des utilisateurs."
)
story.append(PageBreak())

H("2. connexion et prise en main")
B(
    "Ouvrez l'application, saisissez votre identifiant et votre mot de passe, puis cliquez sur "
    "<b>Se connecter</b>. Apres connexion, vous arrivez sur l'ecran <b>Emploi du temps</b>."
)
capture("01-connexion.png", "Capture 1 - Ecran de connexion CIAR-Mali")

H2("2.1 Reperes de l'interface")
bullets([
    "<b>En-tete</b> : annee universitaire, periode, bouton « Actualiser les donnees » et menu « Mon compte ».",
    "<b>Menu lateral</b> : Emploi du temps, Mon relevé de notes, Absences, Messages.",
    "<b>Mon compte</b> : nom de l'etudiant, role, changement de mot de passe et deconnexion.",
    "<b>Badge Messages</b> : nombre de messages non lus.",
])
tip("Apres une mise a jour, utilisez <b>Ctrl+F5</b> pour recharger l'application.")
story.append(PageBreak())

H("3. emploi du temps")
B(
    "L'ecran <b>Emploi du temps</b> affiche la grille de la semaine pour votre groupe/niveau. "
    "Vous pouvez consulter les seances par jour et par creneau, avec le type de cours, l'enseignant "
    "et la salle."
)
capture("02-emploi-du-temps.png", "Capture 2 - Emploi du temps de l'etudiant")

H2("3.1 Lecture de la grille")
bullets([
    "La periode affichee indique le semestre et la semaine (ex. « Semaine 5 : du 14 au 19 decembre 2026 »).",
    "Chaque case indique l'ECUE, le type (CM/TD/TP/Devoir/Examen), l'enseignant, le groupe et la salle.",
    "Les filtres permettent de changer la semaine ou le mode d'affichage selon les options disponibles.",
    "Le bouton <b>Exporter en PDF</b> permet de telecharger l'emploi du temps affiche.",
])
tip("Verifiez la semaine selectionnee si vous ne voyez pas les cours attendus.")
story.append(PageBreak())

H("4. mon releve de notes")
B(
    "L'ecran <b>Mes releves de notes</b> rassemble vos releves officiels, classes par annee "
    "et par semestre. Vous pouvez selectionner la session a consulter."
)
capture("03-mon-releve-notes.png", "Capture 3 - Mon releve de notes")

H2("4.1 Consultation")
bullets([
    "Choisissez la <b>session</b> (Session 1 / Session 2 selon disponibilite).",
    "Parcourez les releves disponibles par annee/semestre.",
    "Utilisez le bouton de telechargement lorsqu'un releve est disponible en PDF.",
])
info(
    "Les releves affiches dependent des publications effectuees par l'administration. "
    "Un releve absent peut signifier qu'il n'est pas encore publie."
)
story.append(PageBreak())

H("5. absences")
B(
    "L'ecran <b>Mes absences</b> presente les absences declarees par les enseignants, seance par seance. "
    "Vous pouvez filtrer par semestre et consulter le nombre de seances suivies/absences."
)
capture("04-absences.png", "Capture 4 - Mes absences")

H2("5.1 A verifier")
bullets([
    "Le semestre selectionne en haut de l'ecran.",
    "Le compteur de seances suivies et d'absences.",
    "Le detail des seances concernees lorsqu'il est affiche.",
])
warn(
    "En cas d'erreur sur une absence, contactez l'enseignant concerne ou l'administration "
    "avec la date, l'ECUE et le creneau."
)
story.append(PageBreak())

H("6. messagerie")
B(
    "Le module <b>Messages</b> affiche les notifications envoyees par l'administration. "
    "Le badge indique le nombre de messages non lus."
)
capture("05-messages.png", "Capture 5 - Messagerie etudiant")
bullets([
    "Ouvrez un message pour le lire ; il peut etre marque comme lu.",
    "Le bouton d'actualisation permet de verifier les nouveaux messages.",
    "Consultez regulierement les messages en periode d'examen ou de publication de resultats.",
])
story.append(PageBreak())

H("7. bonnes pratiques et depannage")
tbl(
    ["Symptome", "Verifier / action"],
    [
        ["Impossible de se connecter", "Verifier identifiant/mot de passe ; demander une reinitialisation a l'administration."],
        ["Emploi du temps vide", "Verifier la semaine, le semestre et l'annee selectionnes ; actualiser les donnees."],
        ["Releve de notes absent", "Verifier la session ; le releve peut ne pas encore etre publie."],
        ["Absence contestee", "Contacter l'enseignant/administration avec la date, l'ECUE et le creneau."],
        ["Ancienne version de la page", "Faire Ctrl+F5 puis recharger /app/."],
    ],
    colWidths=[5.6 * cm, 11.4 * cm],
)

H2("7.1 Points cles a retenir")
bullets([
    "L'etudiant consulte son emploi du temps, ses releves, ses absences et ses messages.",
    "Les donnees visibles sont personnelles (liees a votre compte etudiant).",
    "Le bouton « Actualiser les donnees » recharge les referentiels.",
    "En production, utilisez uniquement vos identifiants personnels.",
])

doc = SimpleDocTemplate(
    str(SORTIE),
    pagesize=A4,
    rightMargin=1.8 * cm,
    leftMargin=1.8 * cm,
    topMargin=1.8 * cm,
    bottomMargin=1.6 * cm,
    title="CIAR-Mali - Guide utilisateur etudiant",
    author="CIAR-Mali",
)
doc.build(story, onFirstPage=page_cover, onLaterPages=page_suivantes)
print("GENERE:", SORTIE)
