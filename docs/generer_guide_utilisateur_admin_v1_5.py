"""Genere le guide utilisateur/administrateur CIAR-Mali version 1.5 (PDF).

Support genere : ne pas committer. Aucun identifiant ni secret n'est inclus.
"""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

SORTIE = Path(__file__).resolve().parent / "guide-utilisateur-administrateur-v1.5.pdf"
SORTIE_RACINE = Path(__file__).resolve().parents[1] / "guide-utilisateur-administrateur.pdf"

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


style("CoverTitle", base="Title", fontSize=28, leading=34, textColor=BLEU,
      alignment=TA_CENTER, spaceAfter=10)
style("CoverSub", fontSize=13.5, leading=18, textColor=BLEU2,
      alignment=TA_CENTER, spaceAfter=7)
style("CoverMeta", fontSize=10, leading=14, textColor=GRIS,
      alignment=TA_CENTER, spaceAfter=4)
style("Section", base="Heading2", fontSize=15, leading=20, textColor=BLEU,
      spaceBefore=14, spaceAfter=8)
style("Sub", base="Heading3", fontSize=11.5, leading=15, textColor=BLEU2,
      spaceBefore=8, spaceAfter=5)
style("Body", fontSize=9.5, leading=13, spaceAfter=5, alignment=TA_JUSTIFY)
style("BodyL", fontSize=9.5, leading=13, spaceAfter=5, alignment=TA_LEFT)
style("Small", fontSize=8.5, leading=11, textColor=GRIS, spaceAfter=4)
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
    données = [[Paragraph(enete, styles["CellH"]) for enete in enetes]]
    for ligne in lignes:
        données.append([Paragraph(str(cellule), styles["Cell"]) for cellule in ligne])
    tableau = Table(données, colWidths=colWidths, repeatRows=1)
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
                      "CIAR-Mali - Guide utilisateur et administrateur - v1.5")
    canvas.drawRightString(A4[0] - 1.8 * cm, 1.1 * cm, f"Page {canvas.getPageNumber()}")
    canvas.drawString(1.8 * cm, 1.1 * cm, "Novembre 2026")
    canvas.restoreState()


# ------------------------------------------------------------------ Couverture
story.append(Spacer(1, 1.8 * cm))
story.append(Paragraph("CIAR-Mali", styles["CoverSub"]))
story.append(Paragraph("GUIDE UTILISATEUR<br/>ET ADMINISTRATEUR", styles["CoverTitle"]))
story.append(
    Paragraph(
        "Emplois du temps, séances, heures, notes, résultats, documents et administration",
        styles["CoverSub"],
    )
)
story.append(Spacer(1, 0.4 * cm))
story.append(
    HRFlowable(width="60%", thickness=1.2, color=BLEU2,
               spaceBefore=8, spaceAfter=16, hAlign="CENTER")
)
story.append(Paragraph("Version 1.5  -  Décembre 2026", styles["CoverMeta"]))
story.append(Paragraph("Production : https://ciar-mali.onrender.com/app/", styles["CoverMeta"]))
story.append(Paragraph("FastAPI + Flutter Web + PostgreSQL/Neon", styles["CoverMeta"]))
story.append(Paragraph("Exécutable Windows autonome : CIAR-Mali.exe", styles["CoverMeta"]))
story.append(Spacer(1, 0.8 * cm))

H2("Dernières mises à jour incluses")
bullets([
    "Nouveau rôle <b>Responsable de classe</b> : suivi cours et passage en séance effectuée, uniquement pour son groupe d'inscription.",
    "Emplois du temps individuels : menu dédié pour admin/gestionnaire et espace « Mon espace » pour l'enseignant, avec filtres année/semestre et export PDF.",
    "Exécutable Windows autonome <b>CIAR-Mali.exe</b> : installation simplifiée, port automatique et base locale dans %LOCALAPPDATA%\\CIAR-Mali\\edt.db.",
    "Saisie des notes : sélecteur de session restauré et option <b>Session 2 : afficher tous les étudiants</b> (y compris ceux ayant déjà valide l'UE).",
    "Credits obtenus hybrides : credits de l'UE validée, sinon credits des ECUE validés, avec realignement des résultats verrouillés.",
    "Copie ponctuelle et explicite des bases Neon, SQLite et MySQL à la demande, avec confirmation avant écrasement.",
    "QR code de vérification signé (format compact v2), page publique de lecture et comportements « authentique / non vérifié / indisponible ».",
    "Ville de signature parametrable dans Documents > Signataires, appliquee aux relevés, PV, attestations, relevés de passage et liste des admis.",
    "Suivi de cours par chapitre/contenu sur les séances et relevés mensuels des heures.",
    "Filtres niveau/année durcis et option de semestre dans les évaluations.",
])
warn(
    "Ce document ne contient aucun identifiant ni mot de passe. Utilisez uniquement vos accès personnels "
    "fournis par l'administration et ne les consignez jamais dans un support partage."
)
story.append(PageBreak())

# ------------------------------------------------------------------ Sommaire
H("Sommaire")
for ligne in [
    "Partie I - Guide utilisateur",
    "1. Presentation et accès",
    "2. Rôles, permissions et périmètres",
    "3. Navigation et filtres partagés",
    "4. Emploi du temps (EDT)",
    "   4.3 Emplois du temps individuels",
    "5. Mes cours, heures et relevés mensuels",
    "6. Séances et suivi de cours",
    "   6.2 Responsable de classe : actions autorisées",
    "7. Absences et surveillances d'examens",
    "8. Notes, résultats et documents",
    "9. Messagerie et notifications",
    "Partie II - Guide administrateur",
    "10. Administration et référentiels",
    "11. Notes avancees : session 2 et credits hybrides",
    "12. Documents, signatures et QR codes",
    "13. Copie et sauvegarde des bases",
    "14. Déploiement et securite",
    "   14.4 Exécutable Windows autonome",
    "15. Depannage courant",
    "16. Points clés à retenir",
]:
    if ligne.startswith("Partie"):
        story.append(Paragraph(f"<b>{ligne}</b>", styles["Toc"]))
    else:
        story.append(Paragraph(ligne, styles["Toc"]))
story.append(PageBreak())

# ------------------------------------------------------------------ Partie I
H("Partie I - Guide utilisateur")
B(
    "Cette partie s'adresse à tous les profils : administrateurs, gestionnaires, enseignants, "
    "étudiants et superviseurs. Elle decrit la connexion, la navigation, la lecture de l'emploi du temps, "
    "le suivi des heures, les séances, les notes et les documents."
)

H("1. Presentation et accès")
B(
    "CIAR-Mali est une application web de gestion des emplois du temps universitaires. Elle couvre "
    "la planification des cours, le suivi des heures enseignantes, les appels et absences, la saisie des notes, "
    "les délibérations, les documents officiels, les surveillances d'examens et la messagerie interne."
)
info(
    "Production : <b>https://ciar-mali.onrender.com/app/</b>. Les API sont exposees sous <b>/api</b> "
    "et la documentation interactive sous <b>/docs</b>. L'interface est en francais et utilisable sur "
    "ordinateur comme sur mobile."
)
H2("1.1 Connexion")
bullets([
    "Ouvrir l'adresse de production dans un navigateur.",
    "Saisir son identifiant et son mot de passe personnels, puis cliquer sur Se connecter.",
    "En cas d'erreur, un message s'affiche sous le formulaire.",
    "Apres connexion, les référentiels sont charges et le semestre courant est sélectionné.",
    "Le menu Mon compte permet de changer le mot de passe et de se deconnecter.",
])
H2("1.2 Session et securite")
B(
    "L'authentification repose sur un jeton conserve par le navigateur. Si le serveur est momentanement "
    "injoignable, l'application conserve le profil local afin de ne pas renvoyer l'utilisateur brutalement "
    "vers la connexion. La deconnection efface le jeton et les données locales."
)

H("2. Rôles, permissions et périmètres")
tbl(["Role", "Périmètre principal"], [
    ["Administrateur", "Accès complet : référentiels, séances, EDT, notes, utilisateurs, imports, génération, surveillances, messagerie, historique des connexions."],
    ["Gestionnaire", "Référentiels, séances, notes, imports, surveillances et consultation des messages. Pas de gestion des comptes."],
    ["Enseignant", "Ses cours, son EDT, ses séances, son suivi d'heures, la saisie des notes de son périmètre, statistiques et absences associées."],
    ["Étudiant / lecteur", "Consultation : EDT personnel et groupes du même niveau, notes, documents, absences et messages. Aucune modification."],
    ["Responsable de classe", "Compte étudiant habilité : même périmètre de consultation que le lecteur, plus « Suivi cours » et « Marquer effectuée » pour son groupe uniquement."],
    ["Superviseur", "Consultation de l'EDT et des surveillances, et messagerie. Pas d'accès aux notes ni aux référentiels."],
], colWidths=[4 * cm, 13 * cm])
H2("2.1 Restrictions appliquees")
bullets([
    "L'EDT étudiant s'ouvre par défaut sur son groupe d'inscription. Il peut consulter les autres groupes du même niveau et de la même année, en lecture seule.",
    "Dans Ressources > Enseignants, un enseignant ne voit que son propre compte.",
    "Dans Séances, un enseignant est limité à ses groupes et à ses propres séances ; le choix d'un groupe adapte les semestres proposés.",
    "Dans Statistiques, les semestres et niveaux proposés à un enseignant sont limités à ses affectations.",
    "En session 2 de saisie, la liste des étudiants est limitée aux cas de rattrapage, sauf activation de l'option « afficher tous les étudiants ».",
    "Le responsable de classe reste limité à son groupe d'inscription : il ne peut ni consulter les autres groupes du niveau, ni créer, modifier, supprimer, verrouiller, annuler ou repasser une séance en planifiée.",
])
warn("Les restrictions sont aussi contrôlées côté API : masquer un bouton ne suffit jamais à contourner un périmètre. Le rôle « Responsable de classe » n'est pas un quatrième compte démo : il doit être attribué à un compte lié à une fiche étudiant.")

H("3. Navigation et filtres partagés")
bullets([
    "Barre supérieure : indicateur de synchronisation, filtres année universitaire et période, actualisation et menu Mon compte.",
    "Menu lateral : Mon espace, Pilotage, Référentiels, Administration, Gestion des notes, Examens et Messagerie.",
    "Le libellé exact « Emploi du temps individuels » figure dans Pilotage pour admin/gestionnaire et dans Mon espace pour enseignant.",
    "Les filtres Année, Semestre, Niveau, Groupe, Enseignant et Salle s'adaptent au rôle et au contexte.",
    "La période propose Impairs, Pairs et les semestres 1 à 10. Un choix de parité sert aux indicateurs ; un numéro désigne un semestre concret.",
    "Le semestre choisi est memORISE et retrouve lors de la connexion suivante.",
    "Un badge sur Messages indique le nombre de notifications non lues.",
])
tip("Si une page parait vide, vérifier d'abord l'année, la période et le semestre sélectionnés dans la barre supérieure.")

H("4. Emploi du temps (EDT)")
B(
    "La page EDT presente la grille hebdomadaire du semestre et de la semaine choisis. Les séances affichent "
    "le code et l'intitulé de l'ECUE, l'enseignant, le groupe et la salle."
)
H2("4.1 Vues et sélection automatique")
bullets([
    "Vues par niveau, groupe, enseignant ou salle : grille hebdomadaire classique.",
    "Lorsqu'un enseignant, un groupe ou une salle est sélectionné, un semestre avec séances reelles est privilege automatiquement.",
    "Vue « Général (tous) » pour administrateur/gestionnaire : grande grille multi-niveaux avec colonnes par créneaux réels groupes par jour, semestres de la parité courante, première colonne figurée et création de séance depuis la grille.",
    "Les niveaux avec séances apparaissent en premier ; une barre de defilement horizontale reste visible en haut pendant le defilement vertical.",
])
H2("4.2 Actions courantes")
B(
    "Un clic sur un creneau vide ouvre la création d'une séance avec le contexte prefrempli. Selon les droits, "
    "la fiche d'une séance permet d'ouvrir la feuille de présence, le suivi de cours, de marquer la séance comme "
    "effectuee, de la modifier ou de la supprimer. Le bouton Conflits signale les chevauchements et le bouton "
    "Exporter en PDF produit un document côté serveur."
)
warn("Une séance marquee « effectuee » est figurée : il faut d'abord la repasser en « planifiee » pour la modifier.")

H2("4.3 Emplois du temps individuels")
B(
    "Le menu « Emploi du temps individuels » est réservé aux administrateurs et gestionnaires dans la section Pilotage. "
    "Les enseignants disposent du même libellé dans « Mon espace », mais la grille est alors strictement limitée à "
    "l'enseignant connecté."
)
bullets([
    "Filtres : année universitaire et période (Impairs, Pairs) ou numéro de semestre de 1 à 10 ; le filtre numérique est transmis comme semestre_numero à l'API.",
    "Bascule heures : « heures effectuées » par défaut ; « heures planifiées » compte chaque séance non annulée pour 2 h, indépendamment de la durée réelle du créneau.",
    "Chaque créneau affiche le code ECUE, l'intitulé ECUE et son volume entre parenthèses, puis « Niveau . Code Filière » et le groupe.",
    "Les dates de début et de fin de semestre apparaissent à l'écran et dans le PDF.",
    "Le relevé porte « Signature de l'enseignant » en bas à gauche et un emplacement de signature en bas à droite.",
    "L'export global produit un seul PDF, une page par enseignant ; l'export enseignant produit une page unique.",
])
tip("Pour vérifier le relevé d'un seul enseignant côté administration, filtrer par enseignant avant d'exporter ; l'espace enseignant ne peut pas afficher un collègue.")

H("5. Mes cours, heures et relevés mensuels")
H2("5.1 Mes cours (enseignant)")
bullets([
    "Un sélecteur Groupe permet de choisir Tous les groupes ou un groupe associe aux enseignements.",
    "Tous les groupes affiche la parité courante de l'année courante.",
    "Un groupe specifique adapte automatiquement le semestre associe dans l'année courante.",
])
H2("5.2 Suivi des heures")
tbl(["Espace", "Role", "Contenu"], [
    ["Suivi de mes heures", "Enseignant", "Heures totales, effectuees, restantes et detail par ECUE (CM, TD, TP)."],
    ["Suivi global", "Enseignant", "Detail par ECUE, repartition par semestre et par parité."],
    ["Heures enseignants", "Admin, gestionnaire", "Suivi de tous les enseignants, avec grade, matricule et exports PDF/CSV."],
    ["Releves mensuels des heures", "Admin, gestionnaire, enseignant", "Releve d'un mois donne (mois et année selects par défaut sur le mois courant), avec export PDF."],
], colWidths=[4.2 * cm, 3.5 * cm, 9.3 * cm])
tip("Les relevés mensuels sont utiles pour justifier les heures effectuees sur une période precise, independamment du semestre.")

H("6. Séances et suivi de cours")
B(
    "La page Séances offre une vue tabulaire filtrable avec semaine, jour, horaire, ECUE, type, groupes, "
    "enseignant, salle, statut et verrou. Elle permet la création manuelle, les séances regulieres sur "
    "plusieurs semaines, la feuille de présence, le changement de statut, la modification, le verrouillage "
    "et la suppression."
)
bullets([
    "La semaine courante du semestre est affichée par défaut ; le sélecteur de semaine contient les semaines du semestre.",
    "Le filtre Tous les groupes charge la parité courante de l'année courante, y compris quand un enseignant est sélectionné.",
    "Une recherche textuelle filtre les séances et affiche un compteur X / Y ; le bouton Réinitialiser efface la recherche et revient à la semaine courante.",
    "Lors de la création, seuls les enseignants ayant une affectation avec un volume > 0 pour le type CM/TD/TP choisi sont proposés.",
    "Les séances verrouillées ne sont jamais ecrasees par une génération automatique.",
])
H2("6.1 Suivi de cours")
B(
    "Le bouton « Suivi cours » d'une séance ouvre un formulaire avec l'intitulé du chapitre et les contenus "
    "enseignes. Ces informations sont enregistrees sur la séance et permettent de documenter la progression "
    "reelle du programme, en complement de la feuille de présence."
)

H2("6.2 Responsable de classe : actions autorisées")
B(
    "Le rôle « Responsable de classe » s'attribue dans Utilisateurs & rôles. Il est obligatoirement lié à une fiche "
    "étudiant : sans cette fiche, l'enregistrement est refusé. Ce n'est pas un menu supplémentaire dans la barre "
    "latérale : c'est un rôle de compte."
)
bullets([
    "Après connexion, le responsable voit les rubriques Emploi du temps, Séances, Documents, Absences et Messages.",
    "Dans Séances ou en ouvrant un créneau de l'EDT, il dispose uniquement de « Suivi cours » et de « Marquer effectuée ».",
    "« Marquer effectuée » est disponible seulement pour une séance planifiée non verrouillée de son groupe ; les CM mutualisés restent inclus lorsqu'ils portent son groupe.",
    "Il ne peut pas annuler une séance, la repasser en planifiée, la verrouiller, la modifier, la supprimer ni en créer une nouvelle.",
    "La feuille de présence, la saisie de notes et les référentiels ne lui sont pas ouverts.",
])
warn("Le compte démo « etud » reste un lecteur et ne doit pas voir ces actions. Pour tester le rôle, créer un compte responsable de classe lié à un étudiant, puis se connecter avec ce compte.")

H("7. Absences et surveillances d'examens")
H2("7.1 Absences")
bullets([
    "Les présences/absences proviennent de l'appel enregistre sur une séance.",
    "Une séance sans appel ne compte ni présence ni absence.",
    "L'étudiant voit sa propre ligne ; l'enseignant voit son périmètre ; admin/gestionnaire voit l'ensemble avec filtres.",
])
H2("7.2 Surveillances")
B(
    "La page Surveillances est reserve aux administrateurs, gestionnaires et superviseurs. Elle permet de "
    "planifier les surveillants par evaluation, de suivre les créneaux, de consulter les statistiques et "
    "d'importer le referentiel des surveillants via un modele Excel."
)

H("8. Notes, résultats et documents")
B(
    "Le module notes couvre la saisie individuelle, la saisie en masse, l'import Excel, le calcul des moyennes "
    "et credits, les délibérations, les points jury, les passages en classe supérieure et les documents PDF."
)
bullets([
    "Un sélecteur de session est disponible dans la saisie ; il demeure actif pour la session 2 et les modèles/imports associés.",
    "En session 2, l'option « afficher tous les étudiants » lève la restriction de rattrapage et affiche aussi les étudiants ayant déjà valide l'UE.",
    "Les credits obtenus suivent une logique hybride : credits de l'UE validée lorsque l'UE est validée, sinon credits des ECUE validés.",
    "Apres une saisie ou un changement de coefficients, recalculer les résultats, actualiser les délibérations puis regenerer les documents.",
])
info(
    "Un résultat « En attente » n'entre pas dans le denominateur du taux de reussite. Une décision ADMIS prime ; "
    "à défaut, le statut Valide est utilise."
)
H2("8.1 Documents disponibles")
bullets([
    "Releves de notes semestriels et annuels, avec QR code de verification.",
    "Proces-verbaux de délibération et attestations de résultats.",
    "Releves récapitulatifs de passage et liste des admis en classe supérieure.",
    "Attestations de diplôme, rapports pédagogiques et exports PDF/CSV (export CSV des éligibles à l'attestation de réussite de diplôme, avec statistiques).",
])
story.append(PageBreak())

H("9. Messagerie et notifications")
B(
    "La page Messages liste les notifications recues. Chaque message peut être marque comme lu, et le bouton "
    "« Tout marquer comme lu » traite l'ensemble des non lus. Seul un administrateur peut composer un message."
)
bullets([
    "Saisir un titre et un texte.",
    "Cocher un ou plusieurs groupes : administrateurs, gestionnaires, enseignants, étudiants ou superviseurs.",
    "La case « Étudiants » couvre les comptes lecteur et responsable de classe ; le compteur affiché inclut les deux.",
    "Le message est envoye aux comptes actifs des groupes cochés et une copie est conservee chez l'expediteur.",
])
story.append(PageBreak())

# ------------------------------------------------------------------ Partie II
H("Partie II - Guide administrateur")
B(
    "Cette partie decrit les taches reservees aux administrateurs et, pour une large part, aux gestionnaires : "
    "comptes, référentiels, génération, notes avancees, documents, copie des bases et déploiement."
)

H("10. Administration et référentiels")
H2("10.1 Comptes utilisateurs")
B(
    "La page Utilisateurs & rôles est strictement reservee aux administrateurs. Elle permet de creer, modifier, "
    "desactiver et supprimer des comptes et d'attribuer les rôles. Le bouton « Comptes par défaut » cree un compte "
    "pour chaque étudiant et enseignant qui n'en possède pas encore, sans modifier les comptes existants."
)
B(
    "Le bouton « Historique connexion » affiche les dernières connexions (identifiant, rôle, date et heure). "
    "La réinitialisation d'un mot de passe se fait avec l'outil prévu côté backend ; le mot de passe temporaire "
    "doit être change des la première connexion."
)
B(
    "Pour créer un « Responsable de classe », choisir ce libellé dans le champ Rôle puis renseigner le champ "
    "« Fiche étudiant liée ». Ce rattachement est obligatoire : il détermine le groupe d'inscription autorisé. "
    "Le champ « Fiche enseignant liée » reste réservé au rôle enseignant."
)
warn("Ne jamais ecrire de mot de passe dans un guide, un ticket ou une capture d'écran.")
H2("10.2 Référentiels")
bullets([
    "Structure : départements, filières, niveaux et groupes.",
    "Programme : UE, ECUE, affectations enseignant/ECUE/groupe, volumes CM/TD/TP et CM mutualises.",
    "Ressources : salles, créneaux horaires, semestres et semaines.",
    "Les ECUE sont identifiés par code et semestre ; les affectations sont rattachées à un semestre.",
    "Les évaluations proposent des options filteres par semestre et année.",
])
H2("10.3 Import Excel")
B(
    "Telecharger le modele, respecter les feuilles et colonnes, importer le classeur, puis vérifier le rapport "
    "d'erreurs ligne par ligne. L'ordre recommande est : structure, enseignants, affectations, puis données."
)

H("11. Notes avancees : session 2 et credits hybrides")
H2("11.1 Session 2 : règle par défaut")
B(
    "Par defaut, la saisie en session 2 n'affiche que les étudiants ayant ete evalues en session 1 et dont l'UE "
    "n'est pas validée. Une absence en session 1 compte comme une evaluation."
)
H2("11.2 Option « afficher tous les étudiants »")
B(
    "La case « Session 2 : afficher tous les étudiants » est disponible dans la saisie et les parcours associes "
    "(modele et import). Lorsqu'elle est cochée, la restriction est levée : tous les étudiants inscrits aux niveaux "
    "de l'UE pour l'année du semestre sont affichés, y compris ceux qui ont déjà valide l'UE. Une pastille "
    "« Tous les étudiants » rappelle que ce mode est actif."
)
tip("Utiliser cette option avec parcimonie : elle sert aux cas où l'administration souhaite enregistrer une note de session 2 pour tous, même sans rattrapage obligatoire.")
H2("11.3 Credits hybrides")
tbl(["Situation", "Credits obtenus"], [
    ["UE validée", "Credits prevus pour l'UE."],
    ["UE non validée mais ECUE validés", "Somme des credits des ECUE validés."],
    ["Résultats déjà verrouillés", "Realignement automatique pour rester cohérent avec la règle hybride."],
], colWidths=[7 * cm, 10 * cm])
B(
    "Cette règle s'applique aux résultats semestriels, aux documents et aux passages. Après un changement, "
    "recalculer les résultats puis regenerer les PDF concernes."
)
H2("11.4 Deliberations, points jury et passages")
bullets([
    "Les délibérations appliquent la décision automatique ; un résultat verrouillé doit être débloqué avant révision.",
    "Les points jury s'ajoutent à la moyenne générale ; les filtres par semestre facilitent la saisie.",
    "Les passages utilisent les deux semestres de l'année et produisent un relevé par étudiant ainsi qu'une liste des admis.",
])

H("12. Documents, signatures et QR codes")
H2("12.1 Paramêtrer la ville de signature")
B(
    "Dans l'espace Documents, le bouton « Signataires » ouvre le dialogue « Signataires des documents ». "
    "En plus du nom, grade et fonction pour le relevé, le PV et l'attestation, un champ unique "
    "« Ville de signature » permet de definir la ville utilisee sur tous les documents. La valeur par défaut "
    "est Bamako ; une valeur vide reprend Bamako."
)
bullets([
    "Relevé de notes : « Fait à <ville>, le <date> » à côté du bloc signature.",
    "PV de délibération et attestation : même ligne ajoutée avant le bloc signature.",
    "Releve récapitulatif de passage et liste des admis : ligne ajoutée avec la même ville.",
    "Le changement de ville est global : il n'est pas à ressaisir par type de document.",
])
warn("Le bouton Signataires n'est pas visible pour un lecteur/étudiant. Seuls administrateur et gestionnaire peuvent modifier ces paramètres.")
H2("12.2 QR code de verification")
B(
    "Chaque relevé de notes porte un QR code signe. Le code contient les données essentielles du relevé et une "
    "signature HMAC-SHA256 calculee avec une sous-cle derivee de SECRET_KEY. Le format compact v2 est utilise "
    "pour les nouveaux relevés ; les anciens codes v1 restent acceptes."
)
tbl(["Etat affiche", "Signification"], [
    ["Releve authentique", "La signature est valide et les données signees sont affichées (étudiant, matricule, semestre, session, moyenne, credits, décision, date d'émission)."],
    ["Relevé non vérifié", "Le code est invalide ou a été altéré. L'endpoint répond quand même HTTP 200 avec valide: false."],
    ["Application indisponible", "Le serveur est injoignable : vérifier la connexion reseau puis reessayer."],
], colWidths=[4.5 * cm, 12.5 * cm])
info(
    "La page publique de verification lit le paramètre ?code= sur /app/. La verification ne consulte pas la base : "
    "un relevé déjà émis reste authentifiable même si les notes sont modifiées ou supprimées plus tard. Elle prouve "
    "l'intégrité du document au moment de son émission, pas que les données sont encore actuelles."
)
warn("Si SECRET_KEY change sur le serveur, tous les anciens QR codes deviennent invalidés. Il n'existe pas d'expiration ni de liste de revocation dans la version actuelle.")

H("13. Copie et sauvegarde des bases")
B(
    "La synchronisation est une copie ponctuelle et explicite, jamais une replication continue. L'outil "
    "synchroniser.ps1 remplace entièrement la base cible après confirmation."
)
tbl(["Sens", "Source -> Cible", "Usage"], [
    ["sqlite-vers-mysql", "SQLite local -> MySQL local", "Mettre à jour la base de sauvegarde MySQL."],
    ["mysql-vers-sqlite", "MySQL local -> SQLite local", "Rapatrier une sauvegarde MySQL vers la base locale."],
    ["sqlite-vers-neon", "SQLite local -> Neon", "Publier une copie locale vers la production."],
    ["neon-vers-sqlite", "Neon -> SQLite local", "Rapatrier la production vers la base locale."],
], colWidths=[4.2 * cm, 6.3 * cm, 6.5 * cm])
bullets([
    "Pour une copie de la production vers les deux bases locales, faire d'abord Neon -> SQLite, puis SQLite -> MySQL.",
    "Le mot de passe MySQL est demande de maniere interactive et n'est jamais ecrit dans un fichier.",
    "La cible est vidée puis rechargée : arrêter le serveur local avant une copie dont la cible est SQLite.",
    "Une sauvegarde de l'ancienne base locale peut être conservee dans le dossier temporaire du poste.",
])
tip("Vérifier après copie le nombre de lignes et un paramètre connu (par exemple la ville de signature) avant de poursuivre le travail.")

H("14. Déploiement et securite")
H2("14.1 Environnement")
tbl(["Element", "Description"], [
    ["Application", "https://ciar-mali.onrender.com/app/"],
    ["API", "/api ; sante : /api/sante ; documentation : /docs"],
    ["Hébergement", "Render, service Dockerisé"],
    ["Base de production", "PostgreSQL managee (Neon)"],
    ["Frontend", "Flutter Web compile puis servi par le backend sous /app/"],
], colWidths=[4.5 * cm, 12.5 * cm])
H2("14.2 Variables d'environnement")
tbl(["Variable", "Role"], [
    ["DATABASE_URL", "Connexion à la base de données"],
    ["SECRET_KEY", "Signature des jetons et des QR codes"],
    ["TOKEN_EXPIRATION_MINUTES", "Duree d'une session"],
    ["CORS_ORIGINS", "Origines autorisees"],
    ["APP_BASE_URL", "URL publique utilisee dans les QR codes"],
], colWidths=[6 * cm, 11 * cm])
warn("Les chaînes de connexion, clés API et secrets ne doivent jamais figurer dans le dépôt ni dans un document partagé.")
H2("14.3 Publier une modification")
bullets([
    "Compiler le frontend après tout changement Flutter : flutter build web --release --base-href /app/",
    "Commiter le code et le résultat compile, puis pousser sur la branche principale.",
    "Publier le miroir utilisé par Render si le flux habituel du projet le prevoit.",
    "Declenche un déploiement manuel Render si aucune cle API locale n'est disponible.",
    "Vérifier /api/sante, /app/ et /docs après déploiement.",
])

H2("14.4 Exécutable Windows autonome")
B(
    "Pour un poste non-informaticien, l'application est également fournie sous forme d'un fichier "
    "<b>CIAR-Mali.exe</b> généré avec PyInstaller en mode « un seul fichier ». Aucun Python, serveur ou "
    "base de données n'est à installer."
)
bullets([
    "Double-cliquer sur CIAR-Mali.exe ; le navigateur s'ouvre automatiquement sur l'interface.",
    "Le programme choisit le premier port libre à partir de 8000 ; l'adresse exacte est affichée dans la fenêtre console.",
    "Les données sont conservées dans %LOCALAPPDATA%\\CIAR-Mali\\edt.db, hors du dossier temporaire d'extraction.",
    "La configuration locale reste intacte : le fichier backend/app/config.py du dépôt de l'exécutable n'est jamais remplacé lors d'une mise à jour.",
    "Contrôle d'intégrité : le SHA256 attendu de ce fichier est 4BF51E1FDBB4892F339E12C7341C4B2BB768CDF9C79F6F6352F523D0B2FEA11B.",
    "L'exécutable est publié depuis le dépôt dédié traored/Projet-gestionUniversitaire, distinct du dépôt web.",
    "Pour une utilisation partagée, renseigner DATABASE_URL dans l'environnement ; sinon l'exécutable fonctionne avec sa base SQLite locale.",
])
tip("Une mise à jour de l'exécutable ne modifie pas la base locale : les comptes et les données saisis restent en place.")

H("15. Depannage courant")
tbl(["Symptome", "Cause probable et action"], [
    ["La page met du temps à s'ouvrir", "Le service gratuit peut sortir de veille : patienter 30 à 60 secondes puis recharger."],
    ["L'EDT étudiant semble vide", "Vérifier l'inscription active, l'année, le niveau et le groupe ; utiliser le filtre groupe du même niveau."],
    ["Les séances sont vides", "Vérifier semestre, semaine courante, filtre groupe/enseignant et recherche active ; cliquer sur Réinitialiser."],
    ["Un semestre n'apparait pas dans les statistiques", "Il ne fait pas partie des affectations de l'enseignant."],
    ["Le taux de reussite parait bas", "Les résultats « En attente » sont exclus : saisir les notes manquantes puis recalculer."],
    ["Aucune absence n'apparait", "Aucun appel n'a ete enregistre pour ces séances."],
    ["Une séance ne peut pas être modifiee", "Elle est marquee effectuee : la repasser en planifiee."],
    ["Un étudiant manque en session 2", "Desactiver temporairement le filtre de rattrapage avec « afficher tous les étudiants » si l'administration le decide."],
    ["Les credits semblerent incohérents", "Recalculer les résultats : la règle hybride UE/ECUE est reappliquee."],
    ["Le QR indique « relevé non vérifié »", "Comparer le PDF : le code a été modifié ou n'est pas un relevé CIAR-Mali."],
    ["Le QR indique « application indisponible »", "Vérifier la connexion reseau et l'etat du service, puis reessayer."],
    ["La ville de signature est incorrecte", "Ouvrir Documents > Signataires et corriger le champ Ville de signature."],
    ["Le rapport pedagogique ne s'exporte pas", "Sélectionner une année et cocher au moins un semestre."],
    ["Le rôle « Responsable de classe » n'apparaît pas", "Reconnecter avec un compte administrateur, ouvrir Utilisateurs & rôles et recharger la page (Ctrl+F5) si le formulaire est ancien."],
    ["Le responsable ne voit pas ses deux actions", "Vérifier que le compte est bien lié à une fiche étudiant et que la séance appartient à son groupe ; une séance déjà effectuée ou annulée masque « Marquer effectuée »."],
    ["Les données de l'.exe semblent perdues", "Elles sont dans %LOCALAPPDATA%\\CIAR-Mali\\edt.db ; ne pas utiliser la base du dépôt web pour tester l'exécutable."],
], colWidths=[5.5 * cm, 11.5 * cm])

H("16. Mises à jour v1.5")
story.append(Paragraph(
    "Cette version du guide intègre les évolutions suivantes (rendu et principes existants conservés) :",
    styles["Body"]
))
story.append(bullets([
    "<b>Attestations de charges d'enseignement :</b> nouveau menu « Attestations » (sous « Relevés mensuels des heures ») pour admin/gestionnaire/enseignant (périmètre enseignant limité). Liste (Matricule, Prénom, Nom, Grade, Heures effectuées), détail par ECUE, téléchargement PDF, export Word (.docx) réservé à l'admin/gestionnaire. Filtre semestre : Tous / Semestres impairs (1,3,5,7,9) / Semestres pairs (2,4,6,8,10), avec année universitaire et semestres courants présélectionnés par défaut. Le modèle mentionne la période (ex. « au titre des semestres impairs (1, 3, 5, 7, 9) de l'année universitaire 2026-2027… »). Les colonnes CM/TD/TP représentent les heures effectuées (séances non annulées).",
    "<b>QR code de vérification (attestations de charges) :</b> chaque attestation de charges PDF porte un QR code signé (même mécanisme que les relevés), permettant de vérifier l'authenticité du document dans l'application CIAR-Mali.",
    "<b>Séances annulées :</b> nouveau menu « Séances annulées » sous « Séances ». Admin/gestionnaire : liste des enseignants ayant au moins une séance annulée (Matricule, Prénom, Nom, Séances effectuées, Séances annulées, Taux) + détail. Enseignant : détail de ses propres séances annulées uniquement.",
    "<b>Navigation enseignant :</b> « Emploi du temps » placé sous « Mes cours » (Mon espace enseignant).",
    "<b>Attestations de réussite de diplôme :</b> contenu mis à jour (civilité, date/lieu de naissance, intitulé filière, mention, formule diplôme, date/signature), prise en compte session 2, cas L3 ingénieur (S5/S6 validés) pris en charge, export CSV des éligibles et statistiques.",
]))

story.append(sp())
H("17. Points clés à retenir")
bullets([
    "L'accès se fait par navigateur avec des identifiants personnels confidentiels.",
    "Les filtres année et période sont partagés par l'ensemble des modules.",
    "L'EDT étudiant ouvre sur son groupe et permet la consultation des autres groupes du même niveau.",
    "Les séances affichent la semaine courante, proposent les semaines du semestre et disposent d'une recherche avec compteur.",
    "Le suivi de cours enregistre chapitre et contenus sur chaque séance.",
    "Les relevés mensuels des heures complementent le suivi global et les exports annuels.",
    "En session 2, l'option « afficher tous les étudiants » est un choix administratif explicite.",
    "Les credits obtenus suivent la règle hybride UE validée, sinon ECUE validés.",
    "La ville de signature est un paramètre global, appliqué à tous les documents officiels.",
    "Le QR code est autonome : il vérifie l'intégrité du relevé émis, sans consulter la base.",
    "Le rôle « Responsable de classe » est un compte étudiant lié à une fiche, limité au suivi cours et au passage en effectuée pour son groupe.",
    "Les emplois du temps individuels offrent un export global en un seul PDF et un export enseignant en une page.",
    "L'exécutable Windows fonctionne en autonomie avec une base locale dans %LOCALAPPDATA%\\CIAR-Mali\\edt.db.",
    "La copie des bases est ponctuelle, explicite et confirmée avant écrasement.",
    "Aucun secret ni identifiant ne doit être documente ou versionne.",
])

sp(0.3)
story.append(
    HRFlowable(width="100%", thickness=0.8,
               color=colors.HexColor("#CCCCCC"), spaceBefore=8, spaceAfter=8)
)
story.append(
    Paragraph(
        "<i>Fin du guide - Version 1.5, Décembre 2026. Ce document décrit le comportement de l'application "
        "déployée. En cas de divergence, le comportement observé en production fait foi.</i>",
        styles["Small"],
    )
)

doc = SimpleDocTemplate(
    str(SORTIE),
    pagesize=A4,
    rightMargin=1.8 * cm,
    leftMargin=1.8 * cm,
    topMargin=1.8 * cm,
    bottomMargin=1.6 * cm,
    title="CIAR-Mali - Guide utilisateur et administrateur v1.5",
    author="CIAR-Mali",
)
doc.build(story, onFirstPage=page_cover, onLaterPages=page_suivantes)
import shutil
shutil.copyfile(SORTIE, SORTIE_RACINE)
print("Guide genere :", SORTIE)
print("Copie racine :", SORTIE_RACINE)
