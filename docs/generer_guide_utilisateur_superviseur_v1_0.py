"""Genere le guide utilisateur du profil superviseur/surveillance CIAR-Mali (PDF).

Les captures sont celles du dossier ``captures-guide-superviseur``.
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
CAPTURES = RACINE / "captures-guide-superviseur"
LOGO = RACINE.parent / "frontend" / "logo_ciar.png"
SORTIE = RACINE / "guide-utilisateur-superviseur-v1.0.pdf"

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
            Image(
                str(chemin),
                width=largeur * cm,
                height=hauteur * cm,
            ),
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
                      "CIAR-Mali - Guide utilisateur superviseur - v1.0")
    canvas.drawRightString(A4[0] - 1.8 * cm, 1.1 * cm, f"Page {canvas.getPageNumber()}")
    canvas.drawString(1.8 * cm, 1.1 * cm, "Decembre 2026")
    canvas.restoreState()


# ------------------------------------------------------------------ Couverture
story.append(Spacer(1, 0.8 * cm))
story.append(Image(str(LOGO), width=7.0 * cm))
story.append(Spacer(1, 0.25 * cm))
story.append(Paragraph("CIAR-Mali", styles["CoverSub"]))
story.append(Paragraph("GUIDE UTILISATEUR<br/>PROFIL SUPERVISEUR / SURVEILLANCE", styles["CoverTitle"]))
story.append(
    Paragraph(
        "Emploi du temps, fiche d'emargement des enseignants, surveillances "
        "d'evaluations et messagerie",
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
    "Les captures d'ecran ont ete realisees avec un compte <b>superviseur</b> de "
    "demonstration cree localement. Ce compte n'est pas deploye en production. "
    "Aucun identifiant ni mot de passe n'est consigne dans ce document."
)
story.append(PageBreak())

# ------------------------------------------------------------------ Sommaire
H("Sommaire")
for ligne in [
    "1. presentation du profil superviseur",
    "2. connexion et prise en main de l'interface",
    "3. emploi du temps et bouton « Emargement »",
    "4. fiche d'emargement des enseignants (PDF)",
    "5. espace « Surveillances »",
    "6. espace « Fiche Emargement » (etudiants)",
    "7. messagerie et notifications",
    "8. bonnes pratiques et depannage",
]:
    story.append(Paragraph(ligne, styles["Toc"]))
story.append(PageBreak())

# ------------------------------------------------------------------ 1
H("1. presentation du profil superviseur")
B(
    "Le profil <b>superviseur</b> est un role de suivi et de controle. Il donne acces "
    "aux emplois du temps, aux surveillances d'evaluations, a la fiche d'emargement "
    "et a la messagerie interne. Il ne permet ni la saisie des notes, ni la modification "
    "des referentiels, ni l'administration des comptes."
)
info(
    "Il n'existe pas de role distinct nomme « superviseur surveillance » : les deux "
    "usages (surveillance des evaluations et emargement) sont couverts par le meme role "
    "<b>superviseur</b>. Le libelle affiche en haut de l'interface est « Superviseur »."
)

H2("1.1 Modules accessibles")
tbl(
    ["Section du menu", "Modules autorises", "Usage principal"],
    [
        ["PILOTAGE", "Emploi du temps", "Consulter la semaine, filtrer, exporter l'emargement des enseignants"],
        ["EXAMENS", "Surveillances", "Planifier les surveillants, importer/exporter en Excel, statistiques"],
        ["EXAMENS", "Fiche Emargement", "Liste des etudiants a signer, export CSV/PDF"],
        ["MESSAGERIE", "Messages", "Lire les notifications envoyees par l'administration"],
        ["En-tete", "Mon compte", "Changer de mot de passe, se deconnecter"],
    ],
    colWidths=[3.0 * cm, 4.4 * cm, 9.6 * cm],
)

H2("1.2 Modules non accessibles")
bullets([
    "Tableau de bord, Seances, Seances annulees, Heures enseignants, EDT individuels (reserves a l'administration et au gestionnaire).",
    "Saisie des notes, points jury, deliberations, documents officiels et statistiques de notes.",
    "Utilisateurs, referentiels, parametres et sauvegardes (administration).",
])
warn(
    "Si un module refuse l'acces, verifiez le role du compte aupres de l'administrateur. "
    "Les endpoints d'export sont proteges : un compte enseignant ou lecteur recoit une erreur 403."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 2
H("2. connexion et prise en main de l'interface")
B(
    "Ouvrez l'application a l'adresse de production, saisissez votre identifiant et votre "
    "mot de passe, puis cliquez sur <b>Se connecter</b>. En cas d'erreur, le message "
    "« Identifiant ou mot de passe incorrect » s'affiche sous le formulaire."
)
capture("01-connexion.png", "Capture 1 - Ecran de connexion CIAR-Mali")

H2("2.1 Elements de l'ecran d'accueil")
bullets([
    "<b>En-tete</b> : nom de l'application, annee universitaire, parite des semestres, etat « Donnees a jour » et bouton « Actualiser les donnees ».",
    "<b>Menu lateral</b> : PILOTAGE, EXAMENS, MESSAGERIE. Le profil superviseur voit uniquement les rubriques autorisees.",
    "<b>Mon compte</b> (en haut a droite) : affiche le nom et le role « Superviseur », avec « Changer de mot de passe » et « Se deconnecter ».",
    "<b>Badge de messagerie</b> : le chiffre indique le nombre de messages non lus.",
])
tip(
    "Apres un deploiement ou une mise a jour, utilisez <b>Ctrl+F5</b> pour forcer le "
    "rechargement du navigateur et eviter d'anciens fichiers JavaScript en cache."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 3
H("3. emploi du temps et bouton « Emargement »")
B(
    "L'ecran <b>Emploi du temps</b> est l'espace de travail principal du superviseur. "
    "Il affiche la grille de la semaine selectionnee, avec les semestres de la parite "
    "courante (impairs ou pairs) et le libelle complet de la periode, par exemple "
    "« Semaine 10 : du 14 au 19 decembre 2026 »."
)
capture("02-emploi-du-temps.png", "Capture 2 - Emploi du temps du profil superviseur")

H2("3.1 Filtres disponibles")
tbl(
    ["Filtre", "Effet"],
    [
        ["Annee universitaire / Semestre", "Determine la periode et les semestres pris en compte."],
        ["Parite (impairs / pairs / tous)", "Affiche les semestres impairs, pairs, ou le semestre de reference."],
        ["Semaine", "Choix de la semaine a consulter et a exporter."],
        ["Niveau / Groupe", "Limite la grille a un niveau ou a un groupe, avec cascade sur les ECUE."],
        ["Type de seance", "CM, TD, TP, Devoir, Examen : colore et filtre les seances."],
    ],
    colWidths=[5.2 * cm, 11.8 * cm],
)

H2("3.2 Bouton « Emargement »")
B(
    "Le bouton <b>Emargement</b> est visible pour les roles admin, gestionnaire et "
    "superviseur. Il genere la fiche d'emargement des enseignants de la <b>semaine "
    "affichee</b> et telecharge le fichier "
    "<b>emargement_enseignants_semaine_N.pdf</b>. La filiere et le niveau affiches "
    "dans le PDF sont ceux de la cible selectionnee dans l'ecran."
)
capture("06-emargement-bouton.png", "Capture 3 - Bouton « Emargement » dans l'emploi du temps", 16.4)
tip(
    "Le bouton « Exporter en PDF » exporte la grille d'emploi du temps, tandis que "
    "« Emargement » exporte la liste des enseignants avec leurs creneaux et cases de signature."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 4
H("4. fiche d'emargement des enseignants (PDF)")
B(
    "Le PDF telecharge comporte un en-tete CIAR fixe : logo CIAR, "
    "« Centre d'Intelligence Artificielle et de Robotique du Mali (CIAR-Mali) » et "
    "« Departement de la Formation ». La periode est indiquee sous la forme "
    "« Semaine 10 : du 14 au 19 decembre 2026 »."
)

H2("4.1 Colonnes du tableau")
tbl(
    ["Colonne", "Contenu"],
    [
        ["N°", "Numero d'ordre de l'enseignant"],
        ["Matricule", "Matricule de l'enseignant"],
        ["Prenom / Nom", "Identite de l'enseignant"],
        ["ECUE", "Code et libelle de l'ECUE, puis entre parentheses le type de cours et les groupes"],
        ["Creneau", "Jour et intervalle horaire de la seance"],
        ["Emargement", "Case blanche destinee a la signature"],
    ],
    colWidths=[2.6 * cm, 14.4 * cm],
)
B(
    "Exemples de libelles : <b>2SIN1321 — Dessin technique (CM, G1, G2)</b>, "
    "<b>1PHY1321 — Physique III (Devoir, G1, G2)</b>, "
    "<b>1LAN1361 — Anglais technique (CM, TD, G1, G2)</b>."
)

H2("4.2 Presentation des ECUE")
bullets([
    "Chaque ECUE occupe une cellule centree sur toutes les lignes de ses creneaux : un seul ECUE peut couvrir deux creneaux ou plus.",
    "Les creneaux sont ordonnes chronologiquement et repondent exactement aux seances de l'ECUE (ex. : 1GEM2120 — Gestion de production sur Lundi 08:00-10:00 et Lundi 10:15-12:15).",
    "Un separateur horizontal continu est trace dans la colonne ECUE sous le dernier creneau de chaque ECUE.",
    "L'identite de l'enseignant reste fusionnee sur l'ensemble de ses lignes.",
])
capture("07-export-pdf-emargement.png", "Capture 4 - Extrait du PDF d'emargement des enseignants", 12.6)
story.append(PageBreak())

# ------------------------------------------------------------------ 5
H("5. espace « Surveillances »")
B(
    "Le module <b>Surveillances</b> permet de planifier les surveillants des evaluations "
    "et de suivre la charge de chacun. Il s'ouvre depuis la rubrique EXAMENS du menu."
)
capture("03-surveillances.png", "Capture 5 - Espace Surveillances")

H2("5.1 Onglets et actions")
tbl(
    ["Zone", "Actions possibles"],
    [
        ["Boutons d'action", "Surveillants, Modele Excel, Importer, Exporter en Excel, Nouvelle surveillance / Saisir une surveillance"],
        ["Onglet « Surveillances »", "Rechercher, filtrer par semestre et niveau, consulter/modifier/supprimer une surveillance"],
        ["Onglet « Statistiques »", "Charge par surveillant (jours, nombre de surveillances, duree, semestres, derniere date) et synthese par semestre"],
    ],
    colWidths=[4.2 * cm, 12.8 * cm],
)

H2("5.2 Colonnes de la liste")
B(
    "Date, ECUE, Niveau, Semestre, Type, Duree, Surveillants, Salle et Actions. "
    "Les types d'evaluation disponibles sont : Examen, Devoir, Controle continu, TP, "
    "Oral, Projet et Rattrapage."
)
tip(
    "Utilisez « Modele Excel » pour obtenir la trame d'import, puis « Importer » pour "
    "charger vos surveillances en masse. Verifiez un extrait avant l'import definitif."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 6
H("6. espace « Fiche Emargement » (etudiants)")
B(
    "Cet espace produit la liste des etudiants a signer pour un devoir ou un examen. "
    "Il est accessible aux administrateurs, gestionnaires et superviseurs."
)
capture("04-fiche-emargement.png", "Capture 6 - Fiche Emargement des etudiants")

H2("6.1 Filtres")
bullets([
    "<b>Annee universitaire</b> et <b>Semestre</b> (tous les semestres possible).",
    "<b>Filiere</b> et <b>Niveau</b>, avec cascade sur les ECUE.",
    "<b>ECUE</b> : un seul ECUE ou tous les ECUE.",
    "<b>Session</b> : session 1 ou session 2.",
    "<b>Type de fiche</b> : Examen ou Devoir.",
])

H2("6.2 Export")
B(
    "Les boutons <b>Exporter en CSV</b> et <b>Exporter en PDF</b> produisent le fichier "
    "nomme <b>fiche_emargement_[type]_[niveau]_session[N]</b>. Les colonnes exportees "
    "sont : Matricule, Prenom, Nom, Date de Naissance, Lieu de Naissance et Emargement."
)
info(
    "L'en-tete du PDF est identique pour la session 1 et la session 2 : logo CIAR, "
    "Centre d'Intelligence Artificielle et de Robotique du Mali (CIAR-Mali), "
    "Departement de la Formation."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 7
H("7. messagerie et notifications")
B(
    "Le module <b>Messages</b> affiche les notifications envoyees par un administrateur. "
    "Le badge du menu indique le nombre de messages non lus. Un message lu est marque "
    "automatiquement lors de sa consultation."
)
capture("05-messages.png", "Capture 7 - Boite de reception du superviseur")
bullets([
    "Les messages concernant le role superviseur sont automatiquement visibles dans ce compte.",
    "L'expediteur conserve une copie de ses envois et peut les supprimer.",
    "En cas de message non affiche, utilisez le bouton d'actualisation puis verifiez votre connexion."
])
story.append(PageBreak())

# ------------------------------------------------------------------ 8
H("8. bonnes pratiques et depannage")
tbl(
    ["Symptome", "Verifier / action"],
    [
        ["Ecran vide ou ancienne version", "Faire Ctrl+F5, puis revenir sur /app/."],
        ["Acces refuse a un export", "Verifier que le compte a le role superviseur ; un enseignant recoit 403."],
        ["Ancienne fiche PDF apres mise a jour", "Verifier GET /api/sante : la version doit être 2026-12-16-emargement-enseignants12."],
        ["Semaine ou planning etranger", "Contrôler l'annee, le semestre et la parite selectionnes en haut de l'ecran."],
        ["Fiche d'emargement vide", "Verifier les filtres niveau/groupe et la semaine, puis cliquer sur « Actualiser »."],
        ["Mot de passe oublie", "Demander une reinitialisation a l'administrateur via « Mon compte » ou au support."],
    ],
    colWidths=[5.6 * cm, 11.4 * cm],
)

H2("8.1 Points cles a retenir")
bullets([
    "Le role superviseur couvre a la fois la surveillance des evaluations et l'emargement.",
    "Le bouton « Emargement » de l'emploi du temps exporte la semaine affichee, pas une periode arbitrary.",
    "Dans le PDF enseignant, chaque ECUE est centre sur ses propres creneaux avec le type et les groupes entre parentheses.",
    "La fiche « Fiche Emargement » concerne les etudiants ; l'export « Emargement » concerne les enseignants.",
    "En production, utiliser exclusivement les identifiants fournis par l'administration."
])

doc = SimpleDocTemplate(
    str(SORTIE),
    pagesize=A4,
    rightMargin=1.8 * cm,
    leftMargin=1.8 * cm,
    topMargin=1.8 * cm,
    bottomMargin=1.6 * cm,
    title="CIAR-Mali - Guide utilisateur superviseur",
    author="CIAR-Mali",
)
doc.build(story, onFirstPage=page_cover, onLaterPages=page_suivantes)
print("GENERE:", SORTIE)
