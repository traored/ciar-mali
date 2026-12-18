"""Genere le guide utilisateur du profil enseignant CIAR-Mali (PDF).

Les captures sont celles du dossier ``captures-guide-enseignant``.
Compte de demonstration local utilise pour les captures : aucun secret dans le PDF.
"""
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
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
CAPTURES = RACINE / "captures-guide-enseignant"
LOGO = RACINE.parent / "frontend" / "logo_ciar.png"
SORTIE = RACINE / "guide-utilisateur-enseignant-v1.0.pdf"

BLEU = colors.HexColor("#0B3D91")
BLEU2 = colors.HexColor("#1F5FA8")
BLEU_CLAIR = colors.HexColor("#EEF4FB")
GRIS = colors.HexColor("#555555")
VERT_BG = colors.HexColor("#EAF7EE")
VERT_BD = colors.HexColor("#27AE60")
INFO_BG = colors.HexColor("#EAF4FF")
INFO_BD = colors.HexColor("#2E86C1")
WARN_BG = colors.HexColor("#FFF4E5")
WARN_BD = colors.HexColor("#E67E22")

styles = getSampleStyleSheet()


def style(nom, base="Normal", **kw):
    styles.add(ParagraphStyle(nom, parent=styles[base], **kw))


style("CoverTitle", base="Title", fontSize=23, leading=29, textColor=BLEU,
      alignment=TA_CENTER, spaceAfter=10)
style("CoverSub", fontSize=12.5, leading=17, textColor=BLEU2,
      alignment=TA_CENTER, spaceAfter=7)
style("CoverMeta", fontSize=10, leading=14, textColor=GRIS,
      alignment=TA_CENTER, spaceAfter=4)
style("Section", base="Heading2", fontSize=15, leading=20, textColor=BLEU,
      spaceBefore=14, spaceAfter=8)
style("Sub", base="Heading3", fontSize=11.5, leading=15, textColor=BLEU2,
      spaceBefore=8, spaceAfter=5)
style("Body", fontSize=9.5, leading=13, spaceAfter=5, alignment=TA_JUSTIFY)
style("BodyL", fontSize=9.5, leading=13, spaceAfter=5, alignment=TA_LEFT)
style("Small", fontSize=8.2, leading=11, textColor=GRIS, alignment=TA_CENTER,
      spaceBefore=3, spaceAfter=9)
style("Cell", fontSize=8.5, leading=11)
style("CellH", fontSize=8.5, leading=11, textColor=colors.white,
      fontName="Helvetica-Bold")
style("Toc", fontSize=9.5, leading=14, leftIndent=10, spaceAfter=2)

story = []


def H(titre):
    story.append(Paragraph(titre, styles["Section"]))


def H2(titre):
    story.append(Paragraph(titre, styles["Sub"]))


def B(texte):
    story.append(Paragraph(texte, styles["Body"]))


def BL(texte):
    story.append(Paragraph(texte, styles["BodyL"]))


def sp(h=0.2):
    story.append(Spacer(1, h * cm))


def bullets(elements):
    story.append(
        ListFlowable(
            [ListItem(Paragraph(element, styles["BodyL"]), leftIndent=8)
             for element in elements],
            bulletType="bullet",
            leftIndent=6,
            bulletFontSize=8,
            spaceBefore=2,
            spaceAfter=6,
        )
    )


def box(titre, texte, fond, bordure):
    tableau = Table(
        [[Paragraph(f"<b>{titre}</b><br/>{texte}", styles["BodyL"])]],
        colWidths=[17 * cm],
    )
    tableau.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), fond),
            ("BOX", (0, 0), (-1, -1), 1, bordure),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ])
    )
    story.append(tableau)
    sp(0.2)


def info(texte):
    box("Information", texte, INFO_BG, INFO_BD)


def warn(texte):
    box("Attention", texte, WARN_BG, WARN_BD)


def tip(texte):
    box("Astuce", texte, VERT_BG, VERT_BD)


def tbl(enetes, lignes, colWidths=None):
    donnees = [[Paragraph(enete, styles["CellH"]) for enete in enetes]]
    for ligne in lignes:
        donnees.append([Paragraph(str(cellule), styles["Cell"]) for cellule in ligne])
    tableau = Table(donnees, colWidths=colWidths, repeatRows=1)
    tableau.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), BLEU2),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BLEU_CLAIR]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#C9D6E3")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 5),
        ])
    )
    story.append(tableau)
    sp(0.25)


def capture(nom, legende, largeur=16.4):
    chemin = CAPTURES / nom
    if not chemin.exists():
        return
    with PILImage.open(chemin) as image:
        largeur_px, hauteur_px = image.size
    hauteur = largeur * hauteur_px / largeur_px
    story.append(
        KeepTogether([
            Image(str(chemin), width=largeur * cm, height=hauteur * cm),
            Paragraph(legende, styles["Small"]),
        ])
    )


def page_cover(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GRIS)
    canvas.drawCentredString(A4[0] / 2, 1.2 * cm,
                             "Document confidentiel - usage interne CIAR-Mali")
    canvas.restoreState()


def page_suivantes(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor("#D6E2F0"))
    canvas.setLineWidth(0.5)
    canvas.line(1.8 * cm, A4[1] - 1.35 * cm, A4[0] - 1.8 * cm, A4[1] - 1.35 * cm)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GRIS)
    canvas.drawString(1.8 * cm, A4[1] - 1.15 * cm,
                      "CIAR-Mali - Guide utilisateur enseignant - v1.0")
    canvas.drawRightString(A4[0] - 1.8 * cm, 1.1 * cm, f"Page {canvas.getPageNumber()}")
    canvas.drawString(1.8 * cm, 1.1 * cm, "Decembre 2026")
    canvas.restoreState()


# ------------------------------------------------------------------ Couverture
story.append(Spacer(1, 0.8 * cm))
story.append(Image(str(LOGO), width=7.0 * cm))
story.append(Spacer(1, 0.25 * cm))
story.append(Paragraph("CIAR-Mali", styles["CoverSub"]))
story.append(Paragraph("GUIDE UTILISATEUR<br/>PROFIL ENSEIGNANT", styles["CoverTitle"]))
story.append(
    Paragraph(
        "Mes cours, emploi du temps, suivi des heures, seances, "
        "attestations, notes et messagerie",
        styles["CoverSub"],
    )
)
story.append(Spacer(1, 0.3 * cm))
story.append(
    HRFlowable(width="60%", thickness=1.2, color=BLEU2,
               spaceBefore=8, spaceAfter=16, hAlign="CENTER")
)
story.append(Paragraph("Version 1.0  -  Decembre 2026", styles["CoverMeta"]))
story.append(Paragraph("Production : https://ciar-mali.onrender.com/app/", styles["CoverMeta"]))
story.append(Paragraph("FastAPI + Flutter Web + MySQL / PostgreSQL", styles["CoverMeta"]))
story.append(Spacer(1, 0.6 * cm))
info(
    "Les captures d'ecran ont ete realisees avec un compte <b>enseignant</b> de "
    "demonstration cree localement. Ce compte n'est pas deploye en production. "
    "Aucun identifiant ni mot de passe n'est consigne dans ce document."
)
story.append(PageBreak())

# ------------------------------------------------------------------ Sommaire
H("Sommaire")
for ligne in [
    "1. presentation du profil enseignant",
    "2. connexion et prise en main",
    "3. mes cours",
    "4. emploi du temps",
    "5. suivi de mes heures et suivi global",
    "6. emploi du temps individuel",
    "7. seances, releves mensuels et attestations",
    "8. notes, absences, programme et ressources",
    "9. messagerie et bonnes pratiques",
]:
    story.append(Paragraph(ligne, styles["Toc"]))
story.append(PageBreak())

# ------------------------------------------------------------------ 1
H("1. presentation du profil enseignant")
B(
    "Le profil <b>enseignant</b> donne acces a l'espace personnel de l'enseignant : "
    "ses cours, son emploi du temps, le suivi de ses heures, ses seances, ses releves "
    "mensuels, ses attestations et la messagerie. Selon les droits accordes, il peut "
    "aussi acceder a la saisie des notes, aux absences, au programme et aux ressources."
)
info(
    "Le menu affiche uniquement les modules autorises pour votre role. Les donnees "
    "affichees (cours, seances, heures) correspondent a l'enseignant associe a votre compte."
)

H2("1.1 Modules accessibles")
tbl(
    ["Section du menu", "Modules", "Usage principal"],
    [
        ["MON ESPACE", "Mes cours / Emploi du temps / Suivi de mes heures / Suivi global / Emploi du temps individuels",
         "Consulter ses cours, sa grille hebdomadaire, ses volumes horaires et son EDT personnel"],
        ["PILOTAGE", "Seances / Seances annulees / Releves mensuels des heures / Attestations",
         "Suivre les seances, consulter les releves mensuels et telecharger les attestations"],
        ["REFERENTIELS", "Programme / Ressources",
         "Consulter le programme et les ressources pedagogiques"],
        ["GESTION DES NOTES", "Saisie des notes / Statistiques / Absences",
         "Saisir les notes, consulter les statistiques et gerer les absences"],
        ["MESSAGERIE", "Messages",
         "Lire les notifications envoyees par l'administration"],
        ["En-tete", "Mon compte",
         "Changer de mot de passe, se deconnecter"],
    ],
    colWidths=[3.2 * cm, 6.2 * cm, 7.6 * cm],
)

warn(
    "Les actions d'administration (utilisateurs, referentiels de structure, imports, "
    "parametres) ne sont pas disponibles pour le profil enseignant."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 2
H("2. connexion et prise en main")
B(
    "Ouvrez l'application a l'adresse de production, saisissez votre identifiant et "
    "votre mot de passe, puis cliquez sur <b>Se connecter</b>. A la connexion, vous "
    "arrivez sur l'espace <b>Mes cours</b>."
)
capture("01-connexion.png", "Capture 1 - Ecran de connexion CIAR-Mali")

H2("2.1 Reperes de l'interface")
bullets([
    "<b>En-tete</b> : annee universitaire, parite des semestres, bouton « Actualiser les donnees » et menu « Mon compte ».",
    "<b>Menu lateral</b> : sections MON ESPACE, PILOTAGE, REFERENTIELS, GESTION DES NOTES et MESSAGERIE.",
    "<b>Mon compte</b> : affiche votre nom et le role « Enseignant », avec « Changer de mot de passe » et « Se deconnecter ».",
    "<b>Badge Messages</b> : indique le nombre de messages non lus.",
])
tip(
    "Apres une mise a jour de l'application, utilisez <b>Ctrl+F5</b> pour forcer le "
    "rechargement du navigateur."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 3
H("3. mes cours")
B(
    "L'ecran <b>Mes cours</b> affiche les cours qui vous sont affectes pour le semestre "
    "ou la periode selectionnee. Il permet de retrouver rapidement les ECUE, les groupes "
    "et les informations utiles pour le suivi pedagogique."
)
capture("02-mes-cours.png", "Capture 2 - Espace Mes cours (accueil enseignant)")

H2("3.1 Utilisation")
bullets([
    "Selectionnez la periode/semestre selon les filtres proposes (semestres impairs, pairs ou toutes les annees).",
    "Consultez la liste des cours affiches et les details associes (ECUE, groupes, etudiants selon la vue).",
    "Utilisez le bouton <b>Actualiser</b> pour recharger les donnees.",
])
info(
    "Les cours affiches dependent des affectations enregistrees par l'administration. "
    "Si un cours manque, contactez l'administration pour verifier l'affectation."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 4
H("4. emploi du temps")
B(
    "L'ecran <b>Emploi du temps</b> presente votre grille hebdomadaire. Vous pouvez "
    "choisir la semaine, la periode et les filtres disponibles pour visualiser vos seances."
)
capture("03-emploi-du-temps.png", "Capture 3 - Emploi du temps de l'enseignant")

H2("4.1 Lecture de la grille")
bullets([
    "La barre superieure indique le semestre, la semaine et la periode (ex. « Semaine 10 : du 14 au 19 decembre 2026 »).",
    "Les seances sont placees par jour et par creneau horaire, avec le code ECUE, l'intitule, le type (CM/TD/TP/Devoir/Examen) et la salle.",
    "Les couleurs distinguent les types de seances selon la legende affichee.",
    "Utilisez les filtres (niveau, groupe, semaine, periode) pour adapter l'affichage.",
])
tip(
    "Verifiez toujours la semaine selectionnee avant de consulter ou de signaler une seance."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 5
H("5. suivi de mes heures et suivi global")
B(
    "Le module <b>Suivi de mes heures</b> permet de suivre le volume horaire realise "
    "par ECUE (CM, TD, TP), les heures effectuees et les heures restantes. "
    "Le module <b>Suivi global</b> offre une vue synthetique sur l'ensemble de vos heures."
)
capture("04-suivi-mes-heures.png", "Capture 4 - Suivi de mes heures")

H2("5.1 Indicateurs")
tbl(
    ["Indicateur", "Signification"],
    [
        ["CM / TD / TP", "Volumes horaires par type de seance"],
        ["TOTALES", "Volume total prevu/planifie pour l'ECUE"],
        ["EFFECTUEES", "Heures deja realisees"],
        ["RESTANTES", "Heures restant a effectuer"],
        ["Progression", "Pourcentage d'avancement du volume horaire"],
    ],
    colWidths=[4.0 * cm, 13.0 * cm],
)
info(
    "Les heures effectuees sont calculees a partir des seances marquees comme effectuees. "
    "Si un ecart apparait, verifiez le statut des seances concernees."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 6
H("6. emploi du temps individuel")
B(
    "L'ecran <b>Emploi du temps individuels</b> (menu Mon espace) affiche votre emploi "
    "du temps personnel. Vous pouvez filtrer par annee/semestre et exporter votre planning en PDF."
)
capture("05-emploi-du-temps-individuel.png", "Capture 5 - Emploi du temps individuel de l'enseignant")

H2("6.1 Actions utiles")
bullets([
    "Verifier vos creneaux personnels sur la periode selectionnee.",
    "Filtrer par annee universitaire ou semestre selon les options disponibles.",
    "Exporter le planning personnel en PDF pour impression ou partage.",
])
tip(
    "Cet ecran est pratique pour obtenir une vue individuelle, sans les seances d'autres enseignants."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 7
H("7. seances, releves mensuels et attestations")
B(
    "La section <b>PILOTAGE</b> regroupe les ecrans de suivi : seances, seances annulees, "
    "releves mensuels des heures et attestations."
)

H2("7.1 Seances et seances annulees")
bullets([
    "<b>Seances</b> : consulter les seances planifiees, leur statut et les informations de cours.",
    "<b>Seances annulees</b> : consulter l'historique des seances annulees.",
    "Selon le workflow en place, le suivi de cours peut etre renseigne (chapitre/contenu) sur les seances concernees.",
])

H2("7.2 Releves mensuels des heures")
B(
    "Le module <b>Releves mensuels des heures</b> presente le detail mensuel des heures "
    "effectuees. Il permet de controler les volumes par mois et de preparer les justificatifs."
)
capture("06-releves-mensuels.png", "Capture 6 - Releves mensuels des heures")

H2("7.3 Attestations")
B(
    "Le module <b>Attestations</b> permet de consulter/generer les attestations de charges "
    "horaires selon les donnees disponibles. Utilisez les filtres proposes (annee, periode) "
    "avant de telecharger le document."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 8
H("8. notes, absences, programme et ressources")
H2("8.1 Saisie des notes et statistiques")
B(
    "Si votre compte y est autorise, le menu <b>Gestion des notes</b> permet d'acceder a "
    "la saisie des notes et aux statistiques. La saisie se fait par ECUE, evaluation et session, "
    "avec enregistrement dans l'application."
)
bullets([
    "Selectionnez l'annee, le semestre, le niveau, l'ECUE et l'evaluation concernes.",
    "Saisissez les notes puis enregistrez.",
    "Consultez les statistiques pour verifier la coherence des resultats.",
])

H2("8.2 Absences")
B(
    "Le module <b>Absences</b> permet de consulter ou gerer les absences selon les droits "
    "de votre profil et les regles de l'etablissement."
)

H2("8.3 Programme et ressources")
B(
    "Les modules <b>Programme</b> et <b>Ressources</b> donnent acces aux referentiels "
    "pedagogiques (UE, ECUE, programme) et aux ressources associees. Ces informations "
    "sont en lecture selon votre profil."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 9
H("9. messagerie et bonnes pratiques")
B(
    "Le module <b>Messages</b> centralise les notifications envoyees par l'administration. "
    "Le badge du menu indique le nombre de messages non lus."
)
capture("07-messages.png", "Capture 7 - Messagerie de l'enseignant")
bullets([
    "Ouvrez un message pour le consulter ; il est marque comme lu.",
    "Verifiez regulierement les messages avant les periodes d'evaluation ou de deliberation.",
    "Utilisez « Actualiser » si un message recent n'apparait pas encore.",
])

H2("9.1 Depannage")
tbl(
    ["Symptome", "Verifier / action"],
    [
        ["Impossible de se connecter", "Verifier l'identifiant/mot de passe ; contacter l'administrateur pour reinitialisation."],
        ["Cours ou seances manquants", "Verifier l'annee/semestre/semaine ; signaler a l'administration si l'affectation manque."],
        ["Heures incorrectes", "Verifier que les seances sont bien marquees effectuees ; consulter le releve mensuel."],
        ["Ancienne version affichee", "Faire Ctrl+F5 puis recharger /app/."],
        ["Message non recu", "Actualiser la page Messages et verifier la connexion reseau."],
    ],
    colWidths=[5.6 * cm, 11.4 * cm],
)

H2("9.2 Points cles a retenir")
bullets([
    "L'ecran d'accueil enseignant est <b>Mes cours</b>.",
    "Le menu lateral donne acces a vos espaces personnels, au pilotage, aux notes et a la messagerie.",
    "Les heures affichees dependent des seances et de leur statut.",
    "Utilisez « Emploi du temps individuels » pour exporter votre planning personnel en PDF.",
    "En production, utilisez uniquement vos identifiants personnels fournis par l'administration.",
])

doc = SimpleDocTemplate(
    str(SORTIE),
    pagesize=A4,
    rightMargin=1.8 * cm,
    leftMargin=1.8 * cm,
    topMargin=1.8 * cm,
    bottomMargin=1.6 * cm,
    title="CIAR-Mali - Guide utilisateur enseignant",
    author="CIAR-Mali",
)
doc.build(story, onFirstPage=page_cover, onLaterPages=page_suivantes)
print("GENERE:", SORTIE)
