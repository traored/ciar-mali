"""Genere le guide utilisateur des profils administrateur / gestionnaire CIAR-Mali (PDF).

Les captures proviennent du dossier ``captures-guide-admin-gestionnaire``.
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
CAPTURES = RACINE / "captures-guide-admin-gestionnaire"
LOGO = RACINE.parent / "frontend" / "logo_ciar.png"
SORTIE = RACINE / "guide-utilisateur-administrateur-gestionnaire-v1.0.pdf"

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


style("CoverTitle", base="Title", fontSize=22, leading=28, textColor=BLEU,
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
style("BodyL", fontSize=9.5, leading=13, spaceAfter=5)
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
                      "CIAR-Mali - Guide administrateur / gestionnaire - v1.0")
    canvas.drawRightString(A4[0] - 1.8 * cm, 1.1 * cm, f"Page {canvas.getPageNumber()}")
    canvas.drawString(1.8 * cm, 1.1 * cm, "Decembre 2026")
    canvas.restoreState()


# ------------------------------------------------------------------ Couverture
story.append(Spacer(1, 0.7 * cm))
story.append(Image(str(LOGO), width=7.0 * cm))
story.append(Spacer(1, 0.25 * cm))
story.append(Paragraph("CIAR-Mali", styles["CoverSub"]))
story.append(Paragraph("GUIDE UTILISATEUR<br/>ADMINISTRATEUR / GESTIONNAIRE", styles["CoverTitle"]))
story.append(
    Paragraph(
        "Tableau de bord, emploi du temps, referentiels, utilisateurs, notes, "
        "examens et messagerie",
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
story.append(Spacer(1, 0.5 * cm))
info(
    "Les captures d'ecran ont ete realisees avec un compte <b>administrateur</b> de "
    "demonstration cree localement. Ce compte n'est pas deploye en production. "
    "Aucun identifiant ni mot de passe n'est consigne dans ce document."
)
story.append(PageBreak())

# ------------------------------------------------------------------ Sommaire
H("Sommaire")
for ligne in [
    "1. presentation des profils administrateur et gestionnaire",
    "2. connexion et prise en main",
    "3. tableau de bord",
    "4. emploi du temps et generation des seances",
    "5. heures enseignants, EDT individuels et attestations",
    "6. referentiels : structure, programme et ressources",
    "7. administration : utilisateurs, import et parametres",
    "8. gestion des notes",
    "9. examens : surveillances et fiche d'emargement",
    "10. messagerie",
    "11. bonnes pratiques et depannage",
]:
    story.append(Paragraph(ligne, styles["Toc"]))
story.append(PageBreak())

# ------------------------------------------------------------------ 1
H("1. presentation des profils administrateur et gestionnaire")
B(
    "Les profils <b>administrateur</b> et <b>gestionnaire</b> pilotent l'ensemble de "
    "l'application : construction de l'emploi du temps, referentiels pedagogiques, "
    "comptes utilisateurs, suivi des heures, notes, examens et messagerie. "
    "Ils disposent des memes modules, a une exception pres : l'administrateur est le "
    "seul a pouvoir gerer les <b>utilisateurs et rôles</b>."
)
info(
    "Le menu affiche uniquement les modules autorises pour votre role. "
    "Le sous-menu « Gestion des notes » est replie par defaut : cliquez dessus "
    "pour afficher ses modules."
)

H2("1.1 Perimetre des deux profils")
tbl(
    ["Section du menu", "Modules", "Observation"],
    [
        ["PILOTAGE", "Tableau de bord, Emploi du temps, Seances, Seances annulees, Heures enseignants, EDT individuels, Releves mensuels, Attestations",
         "Commun aux deux profils"],
        ["REFERENTIELS", "Structure, Programme, Ressources",
         "Commun aux deux profils"],
        ["ADMINISTRATION", "Import Excel, Heures dues par grade, Documents administratifs, Utilisateurs &amp; roles",
         "Utilisateurs &amp; roles : <b>administrateur uniquement</b>"],
        ["GESTION DES NOTES", "Etudiants, Formations, Evaluations, Saisie des notes, Resultats, Deliberations, Points jury, Documents, Statistiques, Absences, Passages",
         "Commun aux deux profils (sous-menu a deplier)"],
        ["EXAMENS", "Surveillances, Fiche Emargement",
         "Commun aux deux profils (et superviseur)"],
        ["MESSAGERIE", "Messages",
         "Commun aux deux profils"],
    ],
    colWidths=[3.0 * cm, 8.6 * cm, 5.4 * cm],
)

warn(
    "Toute modification des referentiels (niveaux, groupes, salles, ECUE, affectations) "
    "peut impacter les emplois du temps, les heures et les exports. Travailler sur la "
    "periode / l'annee universitaire correcte avant toute saisie."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 2
H("2. connexion et prise en main")
B(
    "Ouvrez l'application, saisissez votre identifiant et votre mot de passe, puis "
    "cliquez sur <b>Se connecter</b>. A la connexion, vous arrivez sur le "
    "<b>Tableau de bord</b>."
)
capture("01-connexion.png", "Capture 1 - Ecran de connexion CIAR-Mali")

H2("2.1 Reperes de l'interface")
bullets([
    "<b>En-tete</b> : annee universitaire, parite des semestres, bouton « Actualiser les donnees » et menu « Mon compte ».",
    "<b>Menu lateral</b> : sections PILOTAGE, REFERENTIELS, ADMINISTRATION, GESTION DES NOTES, EXAMENS et MESSAGERIE.",
    "<b>Mon compte</b> : nom, role, « Changer de mot de passe » et « Se deconnecter ».",
    "<b>Badge Messages</b> : nombre de messages non lus.",
])
tip("Apres une mise a jour de l'application, utilisez <b>Ctrl+F5</b> pour forcer le rechargement.")
story.append(PageBreak())

# ------------------------------------------------------------------ 3
H("3. tableau de bord")
B(
    "Le tableau de bord donne une vue d'ensemble de la periode selectionnee : "
    "seances planifiees, heures planifiees et effectuees, taux de realisation, "
    "enseignants actifs, groupes et salles, charge hebdomadaire, alertes et "
    "seances de la semaine."
)
capture("02-tableau-de-bord.png", "Capture 2 - Tableau de bord administrateur")

H2("3.1 Indicateurs et actions")
tbl(
    ["Zone", "Contenu / action"],
    [
        ["Filtres", "Semestre, niveau et semaine : ils determinent tous les indicateurs affiches."],
        ["Indicateurs", "Seances planifiees, heures planifiees, heures effectuees, taux de realisation, enseignants actifs, groupes et salles."],
        ["Charge de la semaine", "Repartition des heures par jour (Lundi au Samedi)."],
        ["Alertes", "Points de vigilance detectes automatiquement (ex. groupes sans seance planifiee)."],
        ["Seances de la semaine", "Detail des seances non annulees, avec ECUE, type, groupe, salle, enseignant et statut."],
        ["Actions", "« Generer l'emploi du temps », « Rapport d'activites (PDF) » et « Actualiser »."],
    ],
    colWidths=[4.2 * cm, 12.8 * cm],
)
info(
    "Le taux de realisation est calcule sur la periode affichee. Si une annee ou une "
    "parite differente est selectionnee en haut de l'ecran, les chiffres changent."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 4
H("4. emploi du temps et generation des seances")
B(
    "L'ecran <b>Emploi du temps</b> affiche la grille des seances pour la semaine "
    "et les filtres choisis. Il permet aussi de generer l'emploi du temps et "
    "d'acceder a la fiche d'emargement de la semaine."
)
capture("03-emploi-du-temps.png", "Capture 3 - Emploi du temps (vue pilotage)")

H2("4.1 Utilisation")
bullets([
    "Selectionnez le semestre, la periode, la semaine et, si besoin, le niveau ou le groupe.",
    "Chaque seance indique l'ECUE, le type (CM, TD, TP, Devoir, Examen), le groupe, la salle et l'enseignant.",
    "Le bouton <b>Emargement</b> ouvre la fiche d'emargement pour la <b>semaine selectionnee</b> (admin, gestionnaire, superviseur).",
    "Le bouton <b>Exporter en PDF</b> produit l'emploi du temps affiche.",
    "Les couples sont determines par la parite du semestre ; la semaine locale est calculee cote serveur.",
])
tip(
    "Avant de generer ou d'exporter, verifiez la semaine affichee dans la barre "
    "(ex. « Semaine 10 : du 14 au 19 decembre 2026 »)."
)

H2("4.2 Seances et seances annulees")
B(
    "Le module <b>Seances</b> permet de creer, modifier, generer ou supprimer des "
    "seances et de suivre leur statut. Le module <b>Seances annulees</b> conserve "
    "l'historique des annulations."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 5
H("5. heures enseignants, EDT individuels et attestations")
B(
    "Le module <b>Heures enseignants</b> consolide les volumes par ECUE et par "
    "enseignant (CM, TD, TP, totaux, heures effectuees et restantes)."
)
capture("04-heures-enseignants.png", "Capture 4 - Suivi des heures enseignants")

H2("5.1 Exports et modules complementaires")
bullets([
    "<b>Heures enseignants</b> : boutons « CSV » et « Exporter en PDF », avec vue « Suivi par enseignant ».",
    "<b>Emploi du temps individuels</b> : planning d'un enseignant, filtrable et exportable en PDF.",
    "<b>Releves mensuels des heures</b> : charges mensuelles par enseignant, avec export.",
    "<b>Attestations</b> : generation d'attestations de charges au format Word ou PDF.",
])
info(
    "Les heures effectuees proviennent des seances marquees comme effectuees. "
    "Un ecart peut indiquer une seance non mise a jour."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 6
H("6. referentiels : structure, programme et ressources")
B(
    "L'ecran <b>Structure</b> regroupe trois onglets de referentiels pedagogiques. "
    "Ils servent de base a la generation des emplois du temps et au calcul des heures."
)
capture("05-structure.png", "Capture 5 - Referentiels pedagogiques")

tbl(
    ["Onglet", "Contenu"],
    [
        ["Structure pedagogique", "Departements, filieres, niveaux et groupes d'etudiants."],
        ["Programme academique", "Semestres, semaines de cours, UE, ECUE et affectations (CM communs inclus)."],
        ["Ressources", "Enseignants, salles et creneaux horaires."],
    ],
    colWidths=[4.6 * cm, 12.4 * cm],
)
warn(
    "Supprimer ou renommer un referentiel utilise par des seances existantes peut "
    "desorganiser les donnees. Verifiez les dependances avant toute suppression."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 7
H("7. administration : utilisateurs, import et parametres")

H2("7.1 Utilisateurs et roles (administrateur)")
B(
    "Le module <b>Utilisateurs &amp; roles</b> liste les comptes et permet de creer "
    "un utilisateur, d'attribuer un role, de le lier a un enseignant ou a un etudiant, "
    "et de reinitialiser son mot de passe."
)
capture("06-utilisateurs-roles.png", "Capture 6 - Gestion des utilisateurs et des roles")

tbl(
    ["Role", "Profil correspondant"],
    [
        ["admin", "Administrateur : acces integral, y compris utilisateurs et roles."],
        ["gestionnaire", "Gestionnaire : memes modules que l'administrateur, sauf utilisateurs et roles."],
        ["enseignant", "Enseignant : ses cours, son EDT, ses heures, ses notes et seances."],
        ["lecteur", "Profil etudiant : EDT, releve de notes, absences et messages."],
        ["responsable_classe", "Suivi de classe, selon les droits accordes."],
        ["superviseur", "Surveillances et fiche d'emargement."],
    ],
    colWidths=[4.2 * cm, 12.8 * cm],
)
warn(
    "Le role « lecteur » correspond au profil etudiant. N'attribuez un role "
    "d'administration qu'a des comptes de confiance, et desactivez les comptes "
    "inutilises."
)

H2("7.2 Import Excel")
B(
    "L'import Excel charge les referentiels en masse depuis un classeur normalise."
)
capture("07-import-excel.png", "Capture 7 - Import Excel des referentiels")
bullets([
    "Telechargez le modele depuis l'ecran.",
    "Deposez le fichier .xlsx ou .xlsm (20 Mo maximum recommande).",
    "Lancez l'import puis lisez le <b>rapport d'importation</b> pour verifier les lignes acceptees et rejettees.",
    "Corrigez le classeur et reimportez si necessaire.",
])

H2("7.3 Parametres et documents administratifs")
B(
    "<b>Heures dues par grade</b> definit le bareme utilise pour calculer les heures "
    "supplementaires : modifier une valeur puis cliquer sur <b>Enregistrer</b>. "
    "<b>Documents administratifs</b> permet de parametrer les lignes du rapport et "
    "de generer un document DOCX."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 8
H("8. gestion des notes")
info(
    "Dans le menu lateral, cliquez sur <b>Gestion des notes</b> pour deplier le "
    "sous-menu. Cliquez de nouveau pour le replier."
)

H2("8.1 Etudiants, formations et evaluations")
B(
    "Le module <b>Etudiants</b> gere les dossiers et le parcours des etudiants. "
    "<b>Formations</b> presente les filieres, niveaux, semestres, UE et ECUE. "
    "<b>Evaluations</b> definit les sessions et evaluations utilisees pour la saisie."
)
capture("08-notes-etudiants.png", "Capture 8 - Module Etudiants (gestion des notes)")

H2("8.2 Saisie des notes")
B(
    "La <b>Saisie des notes</b> accepte la saisie individuelle, la saisie en masse "
    "et l'import Excel, par evaluation."
)
capture("09-saisie-notes.png", "Capture 9 - Saisie des notes")
bullets([
    "Selectionnez l'annee, le semestre, le niveau, l'ECUE et l'evaluation.",
    "Saisissez les notes puis enregistrez ; verifiez le rapport d'import le cas echeant.",
    "Controlez les resultats avec le module Statistiques.",
])

H2("8.3 Resultats et deliberations")
B(
    "Le module <b>Resultats</b> calcule les moyennes et credits par semestre. "
    "Le module <b>Deliberations</b> applique la delibration automatique, "
    "permet de deverrouiller un resultat et alimente les <b>Points jury</b> et les "
    "<b>Passages en classe superieure</b>."
)
capture("10-resultats.png", "Capture 10 - Calcul des resultats")
capture("11-deliberations.png", "Capture 11 - Deliberations")
tip(
    "Avant une deliberation, verifiez que toutes les notes sont saisies et que "
    "les sessions 1 et 2 sont renseignees selon les regles en vigueur."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 9
H("9. examens : surveillances et fiche d'emargement")

H2("9.1 Surveillances")
B(
    "Le module <b>Surveillances</b> planifie les surveillances d'examens et "
    "permet d'affecter les surveillants selon les creneaux et les salles."
)
capture("12-surveillances.png", "Capture 12 - Planification des surveillances")

H2("9.2 Fiche Emargement")
B(
    "La <b>Fiche Emargement</b> liste les etudiants concernes par une seance ou "
    "une surveillance, avec les colonnes : N°, Matricule, Prenom, Nom, ECUE, "
    "Creneau et Emargement."
)
capture("13-fiche-emargement.png", "Capture 13 - Fiche d'emargement")
bullets([
    "Les donnees sont filtrees comme le tableau de bord (type + cible_id) : aucun melange entre niveaux ou groupes.",
    "Les filtres disponibles sont : niveau, groupe, enseignant, salle et global.",
    "La periode est affichee sous la forme « Semaine 10 : du 14 au 19 decembre 2026 ».",
    "Les ECUE sont presentes par bloc avec le type et les groupes entre parentheses ; les creneaux correspondants sont alignes.",
    "Les boutons <b>Exporter en CSV</b> et <b>Exporter en PDF</b> produisent la fiche pour la selection courante.",
])
info(
    "Le bouton « Emargement » de l'emploi du temps ouvre directement cette fiche "
    "pour la semaine selectionnee. Le PDF porte l'en-tete CIAR-Mali fixe "
    "(logo, Centre d'Intelligence Artificielle et de Robotique du Mali (CIAR-Mali), "
    "Departement de la Formation)."
)
story.append(PageBreak())

# ------------------------------------------------------------------ 10
H("10. messagerie")
B(
    "Le module <b>Messages</b> centralise les notifications et permet d'ecrire aux "
    "utilisateurs. Le badge du menu indique le nombre de messages non lus."
)
capture("14-messages.png", "Capture 14 - Messagerie administrateur")
bullets([
    "Cliquez sur <b>Nouveau message</b> pour rediger un message.",
    "Ouvrez un message pour le lire ; utilisez « Marquer comme lu » ou « Supprimer » selon le cas.",
    "Utilisez « Reessayer » en cas d'echec de chargement.",
])
story.append(PageBreak())

# ------------------------------------------------------------------ 11
H("11. bonnes pratiques et depannage")
tbl(
    ["Symptome", "Verifier / action"],
    [
        ["Emploi du temps vide ou incoherent", "Verifier l'annee, la parite, le semestre et la semaine ; actualiser les donnees."],
        ["Seances manquantes", "Verifier les affectations dans Programme et relancer la generation des seances."],
        ["Heures incorrectes", "Verifier le statut des seances (effectuee / planifiee) et le bareme « Heures dues par grade »."],
        ["Notes non visibles", "Verifier l'evaluation, la session et le module Resultats / Deliberations."],
        ["Export emargement vide", "Verifier les filtres de la fiche (niveau, groupe, enseignant, salle, global) et la semaine selectionnee."],
        ["Ancienne version affichee", "Faire Ctrl+F5 puis recharger /app/."],
        ["Acces refuse a un module", "Verifier le role attribue dans « Utilisateurs &amp; roles » (administrateur uniquement)."],
    ],
    colWidths=[5.6 * cm, 11.4 * cm],
)

H2("11.1 Points cles a retenir")
bullets([
    "Le tableau de bord est l'ecran d'accueil des profils administrateur et gestionnaire.",
    "Seul l'administrateur peut gerer les utilisateurs et les roles.",
    "Le sous-menu « Gestion des notes » doit etre deplie pour acceder a ses modules.",
    "La fiche d'emargement est filtree comme le tableau de bord et exportable en CSV/PDF.",
    "Verifiez toujours la periode et les filtres avant une generation, une saisie ou un export.",
    "En production, utilisez uniquement vos identifiants personnels fournis par l'administration.",
])

doc = SimpleDocTemplate(
    str(SORTIE),
    pagesize=A4,
    rightMargin=1.8 * cm,
    leftMargin=1.8 * cm,
    topMargin=1.8 * cm,
    bottomMargin=1.6 * cm,
    title="CIAR-Mali - Guide utilisateur administrateur / gestionnaire",
    author="CIAR-Mali",
)
doc.build(story, onFirstPage=page_cover, onLaterPages=page_suivantes)
print("GENERE:", SORTIE)
