"""Génère la conception architecturale et détaillée CIAR-Mali v1.5 (PDF).

Support généré localement : ne pas committer. Aucun identifiant, mot de passe,
clé API ni secret n'est inclus dans le document.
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

SORTIE = Path(__file__).resolve().parent / "conception-architecturale-ciar-mali-v1.5.pdf"
SORTIE_RACINE = Path(__file__).resolve().parents[1] / "conception-architecturale-ciar-mali.pdf"

BLEU = colors.HexColor("#0B3D91")
BLEU2 = colors.HexColor("#1F5FA8")
BLEU_CLAIR = colors.HexColor("#EEF4FB")
GRIS = colors.HexColor("#555555")
GRIS_CLAIR = colors.HexColor("#F5F7FA")
VERT_BG = colors.HexColor("#EAF7EE")
VERT_BD = colors.HexColor("#27AE60")
INFO_BG = colors.HexColor("#EAF4FF")
INFO_BD = colors.HexColor("#2E86C1")
WARN_BG = colors.HexColor("#FFF4E5")
WARN_BD = colors.HexColor("#E67E22")
VIOLET_BG = colors.HexColor("#F3EDFF")
VIOLET_BD = colors.HexColor("#8E44AD")
BORD = colors.HexColor("#C9D6E3")

styles = getSampleStyleSheet()


def style(nom, base="Normal", **kw):
    styles.add(ParagraphStyle(nom, parent=styles[base], **kw))


style("CoverTitle", base="Title", fontSize=27, leading=33, textColor=BLEU,
      alignment=TA_CENTER, spaceAfter=8)
style("CoverSub", fontSize=12.5, leading=17, textColor=BLEU2,
      alignment=TA_CENTER, spaceAfter=5)
style("CoverMeta", fontSize=9.5, leading=13, textColor=GRIS,
      alignment=TA_CENTER, spaceAfter=3)
style("Section", base="Heading2", fontSize=14.5, leading=19, textColor=BLEU,
      spaceBefore=12, spaceAfter=7)
style("Sub", base="Heading3", fontSize=11.3, leading=14.5, textColor=BLEU2,
      spaceBefore=8, spaceAfter=5)
style("Body", fontSize=9.2, leading=12.5, spaceAfter=5, alignment=TA_JUSTIFY)
style("BodyL", fontSize=9.2, leading=12.5, spaceAfter=5, alignment=TA_LEFT)
style("Small", fontSize=8.3, leading=10.8, textColor=GRIS, spaceAfter=4)
style("Cell", fontSize=8.2, leading=10.5)
style("CellH", fontSize=8.2, leading=10.5, textColor=colors.white,
      fontName="Helvetica-Bold")
style("Diag", fontSize=7.8, leading=10)
style("DiagT", fontSize=8.2, leading=10.5, fontName="Helvetica-Bold", textColor=BLEU)
style("Arrow", fontSize=11, leading=13, alignment=TA_CENTER, textColor=BLEU2,
      fontName="Helvetica-Bold")
style("Toc", fontSize=9.2, leading=13.5, leftIndent=8, spaceAfter=2)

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
            bulletFontSize=7.5,
            spaceBefore=2,
            spaceAfter=5,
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
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(tableau)
    sp(0.18)


def info(texte):
    box("Information", texte, INFO_BG, INFO_BD)


def warn(texte):
    box("Attention", texte, WARN_BG, WARN_BD)


def tip(texte):
    box("Astuce", texte, VERT_BG, VERT_BD)


def tbl(enetes, lignes, colWidths=None, fontSize=8.2):
    donnees = [[Paragraph(enete, styles["CellH"]) for enete in enetes]]
    for ligne in lignes:
        donnees.append([Paragraph(str(cellule), styles["Cell"]) for cellule in ligne])
    tableau = Table(donnees, colWidths=colWidths, repeatRows=1)
    tableau.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), BLEU2),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BLEU_CLAIR]),
            ("GRID", (0, 0), (-1, -1), 0.45, BORD),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 4.5),
        ])
    )
    story.append(tableau)
    sp(0.22)


def caption(texte):
    story.append(Paragraph(f"<i>{texte}</i>", styles["Small"]))
    sp(0.15)


def diagram_card(titre, lignes, largeur=8.2, fond=BLEU_CLAIR, bordure=BLEU2):
    contenu = f"<b>{titre}</b><br/>" + "<br/>".join(lignes)
    tableau = Table([[Paragraph(contenu, styles["Diag"])]], colWidths=[largeur * cm])
    tableau.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), fond),
            ("BOX", (0, 0), (-1, -1), 0.9, bordure),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ])
    )
    return tableau


def flow(etapes, titre=None):
    """Diagramme vertical de traitements avec flèches ASCII."""
    if titre:
        story.append(Paragraph(f"<b>{titre}</b>", styles["DiagT"]))
    donnees = []
    for index, (titre_etape, lignes) in enumerate(etapes):
        donnees.append([diagram_card(titre_etape, lignes, largeur=16.6)])
        if index < len(etapes) - 1:
            donnees.append([Paragraph("v", styles["Arrow"])])
    tableau = Table(donnees, colWidths=[17 * cm])
    tableau.setStyle(
        TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 1),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ])
    )
    story.append(tableau)
    sp(0.22)


def flow_horizontal(etapes, titre=None):
    """Diagramme horizontal simplifié : [boite] -> [boite] -> ..."""
    if titre:
        story.append(Paragraph(f"<b>{titre}</b>", styles["DiagT"]))
    n = len(etapes)
    largeur = 16.6 / n
    donnees = [[]]
    for index, (titre_etape, lignes) in enumerate(etapes):
        if index:
            donnees[0].append(Paragraph("->", styles["Arrow"]))
        donnees[0].append(diagram_card(titre_etape, lignes, largeur=largeur))
    tableau = Table(donnees, colWidths=[0.5 * cm if i % 2 else largeur * cm
                                        for i in range(2 * n - 1)])
    tableau.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("LEFTPADDING", (0, 0), (-1, -1), 1),
            ("RIGHTPADDING", (0, 0), (-1, -1), 1),
            ("TOPPADDING", (0, 0), (-1, -1), 1),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ])
    )
    story.append(tableau)
    sp(0.22)


def sequence(participants, messages, titre=None):
    """Schéma de séquence simplifié : chaque message est placé sur la colonne cible."""
    if titre:
        story.append(Paragraph(f"<b>{titre}</b>", styles["DiagT"]))
    largeur = 17 / len(participants)
    donnees = [[Paragraph(f"<b>{p}</b>", styles["CellH"]) for p in participants]]
    for source, cible, texte in messages:
        ligne = [""] * len(participants)
        index = participants.index(cible)
        ligne[index] = Paragraph(
            f"<b>{source} -&gt; {cible}</b><br/>{texte}", styles["Cell"]
        )
        donnees.append(ligne)
    tableau = Table(donnees, colWidths=[largeur * cm] * len(participants), repeatRows=1)
    tableau.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), BLEU2),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BLEU_CLAIR]),
            ("GRID", (0, 0), (-1, -1), 0.45, BORD),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 4),
        ])
    )
    story.append(tableau)
    caption("Les colonnes matérialisent les participants ; chaque message est placé sur la colonne du destinataire.")


def class_cards(cartes, colonnes=2):
    """Cartes de classes / entités disposées en grille."""
    largeur = (16.6 - (colonnes - 1) * 0.3) / colonnes
    donnees = []
    for debut in range(0, len(cartes), colonnes):
        ligne = []
        for carte in cartes[debut:debut + colonnes]:
            titre, lignes = carte
            ligne.append(diagram_card(titre, lignes, largeur=largeur))
        while len(ligne) < colonnes:
            ligne.append("")
        donnees.append(ligne)
    tableau = Table(donnees, colWidths=[largeur * cm] * colonnes)
    tableau.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 1),
            ("RIGHTPADDING", (0, 0), (-1, -1), 1),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ])
    )
    story.append(tableau)
    sp(0.22)


def use_case(acteurs, cas):
    gauche = diagram_card(
        "Acteurs", acteurs, largeur=4.2, fond=VERT_BG, bordure=VERT_BD
    )
    droite = diagram_card(
        "Système CIAR-Mali", cas, largeur=12.4, fond=BLEU_CLAIR, bordure=BLEU2
    )
    tableau = Table([[gauche, droite]], colWidths=[4.4 * cm, 12.6 * cm])
    tableau.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ])
    )
    story.append(tableau)
    sp(0.22)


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
                      "CIAR-Mali - Conception architecturale et détaillée - v1.4")
    canvas.drawRightString(A4[0] - 1.8 * cm, 1.1 * cm, f"Page {canvas.getPageNumber()}")
    canvas.drawString(1.8 * cm, 1.1 * cm, "Novembre 2026")
    canvas.restoreState()


# ------------------------------------------------------------------ Couverture
story.append(Spacer(1, 1.5 * cm))
story.append(Paragraph("DOCUMENT DE CONCEPTION", styles["CoverSub"]))
story.append(Paragraph("CIAR-Mali", styles["CoverTitle"]))
story.append(Paragraph("Conception architecturale<br/>et détaillée", styles["CoverTitle"]))
story.append(
    Paragraph(
        "Acteurs, cas d'utilisation, architecture, modèle de domaine, modèle de données, "
        "flux dynamiques, API, déploiement et exploitation.",
        styles["CoverSub"],
    )
)
story.append(Spacer(1, 0.3 * cm))
story.append(
    HRFlowable(width="65%", thickness=1.2, color=BLEU2,
               spaceBefore=6, spaceAfter=12, hAlign="CENTER")
)
tbl(["Élément", "Valeur"], [
    ["Application", "CIAR-Mali — Gestion des emplois du temps universitaires"],
    ["Production", "https://ciar-mali.onrender.com/app/"],
    ["Pile technique", "Flutter Web · FastAPI/Python · PostgreSQL/Neon · SQLite/MySQL local · Render/Docker · PyInstaller/Windows"],
    ["Périmètre", "EDT, EDT individuels, séances, heures, notes/résultats, documents, absences, surveillances, messagerie, administration"],
    ["Version", "1.4 — Novembre 2026"],
], colWidths=[3.5 * cm, 13.5 * cm], fontSize=8.5)

H2("Dernières mises à jour intégrées")
bullets([
    "Rôle <b>responsable_classe</b> : compte étudiant lié à une fiche, limité au suivi de cours et au passage en effectuée pour son groupe.",
    "Emploi du temps individuels : service dédié, filtres année/période/semestre_numero, export global en un PDF et export enseignant en une page.",
    "Exécutable Windows <b>CIAR-Mali.exe</b> : distribution PyInstaller autonome, port automatique et base SQLite dans %LOCALAPPDATA%\\CIAR-Mali\\edt.db.",
    "Session 2 : sélecteur de session restauré et option <b>inclure_tous</b> « afficher tous les étudiants » sur la saisie, les modèles et l'import.",
    "Crédits hybrides : crédits de l'UE validée, sinon crédits des ECUE validés, avec réalignement des résultats verrouillés.",
    "Copie ponctuelle et explicite SQLite / MySQL / Neon en quatre sens, avec confirmation avant écrasement.",
    "QR code signé HMAC-SHA256, formats v1 et v2 compact, endpoint public sans accès base, trois états d'affichage.",
    "Ville de signature globale stockée dans Parametre et appliquée à relevés, PV, attestations, relevés de passage et liste des admis.",
    "Suivi de cours (chapitre/contenus) sur les séances et relevés mensuels des heures avec export XLSX.",
    "Filtres niveau/année durcis sur les résultats et la saisie, filtre semestre ajouté aux évaluations.",
])
warn("Ce document ne contient aucun identifiant, mot de passe, jeton, chaîne de connexion ni secret de production. "
     "Seuls les noms de variables d'environnement sont cités.")
story.append(PageBreak())

# ------------------------------------------------------------------ Sommaire
H("Sommaire")
for ligne in [
    "1. Introduction et vue d'ensemble",
    "   1.1 Objectifs et périmètre fonctionnel",
    "   1.2 Acteurs du système",
    "   1.3 Périmètre technique hors champ",
    "2. Architecture logicielle",
    "   2.1 Vue en couches",
    "   2.2 Composants et responsabilités",
    "   2.3 Principes de conception",
    "   2.4 Modules backend et frontières",
    "3. Cas d'utilisation",
    "   3.1 Vue globale",
    "   3.2 Cas transverses et nouveaux services",
    "   3.3 Planification, EDT, heures et suivi de cours",
    "   3.4 Notes, résultats, documents et administration",
    "4. Modèle de domaine",
    "   4.1 Vue globale",
    "   4.2 Classes par domaine",
    "   4.3 Relations et cardinalités",
    "   4.4 Cycles de vie",
    "5. Modèle de données",
    "   5.1 Schéma relationnel simplifié",
    "   5.2 Tables par domaine",
    "   5.3 Contraintes, énumérations et paramètres",
    "6. Flux et règles clés de la v1.5",
    "   6.1 Authentification et périmètre",
    "   6.2 EDT, séances et suivi de cours",
    "   6.3 Session 2 et inclure_tous",
    "   6.4 Crédits hybrides",
    "   6.5 QR : émission et vérification",
    "   6.6 Ville de signature",
    "   6.7 Heures mensuelles et copie des bases",
    "   6.8 Délibération, passage et documents",
    "   6.9 Emploi du temps individuels et exécutable Windows",
    "7. API et permissions",
    "   7.1 Routeurs et endpoints",
    "   7.2 Endpoints introduits ou modifiés en v1.4",
    "   7.3 Matrice des permissions",
    "   7.4 Règles de périmètre détaillées",
    "8. Déploiement, sécurité et exploitation",
    "   8.1 Architecture de déploiement",
    "   8.2 Configuration et sécurité",
    "   8.3 Sauvegarde et copie à la demande",
    "   8.4 Procédure de publication",
    "   8.5 Observabilité et maintenance",
    "   8.6 Exécutable Windows et dépôt dédié",
    "9. Annexes",
    "   9.1 Inventaire API détaillé",
    "   9.2 Paramètres et règles de calcul",
    "   9.3 Checklist de vérification v1.5",
    "   9.4 Glossaire",
]:
    story.append(Paragraph(ligne, styles["Toc"]))
story.append(PageBreak())

# ------------------------------------------------------------------ 1
H("1. Introduction et vue d'ensemble")
B(
    "CIAR-Mali est une application web intégrée de gestion des emplois du temps universitaires. "
    "Elle couvre la planification des cours, le suivi des heures enseignantes, la gestion complète "
    "des notes et résultats, le suivi des absences, l'organisation des surveillances d'examens, "
    "la production de documents officiels, la messagerie interne et l'administration des comptes. "
    "Ce document décrit la conception telle qu'implémentée dans la version 1.4, en s'appuyant sur "
    "les modèles, routeurs, services et scripts présents dans le dépôt."
)

H2("1.1 Objectifs et périmètre fonctionnel")
bullets([
    "<b>Planification</b> : référentiels académiques, affectations, génération automatique d'EDT avec contrôle des conflits, "
    "conservation des séances verrouillées, gestion manuelle, vue « Général (tous) » et grilles par parité.",
    "<b>Suivi pédagogique</b> : heures planifiées/effectuées/restantes, relevés mensuels avec export XLSX, "
    "feuilles de présence, absences et suivi de cours par chapitre/contenus.",
    "<b>Gestion des notes</b> : étudiants et inscriptions, évaluations filtrées par semestre, saisie individuelle/masse/import, "
    "session 2 avec option d'affichage de tous les étudiants, calcul des moyennes, crédits hybrides, points jury, "
    "délibérations, passages et documents.",
    "<b>Documents et confiance</b> : relevés, PV, attestations, relevés de passage et listes d'admis avec ville de signature "
    "paramétrable ; QR code signé sur les relevés, vérifiable publiquement sans accès base.",
    "<b>Examens et communication</b> : surveillants, surveillances d'évaluations, statistiques et messagerie ciblée par rôle.",
    "<b>Transverse</b> : authentification JWT, rôles et périmètres, historique des connexions, imports/exports Excel/PDF/CSV, "
    "copie à la demande des bases et publication contrôlée du miroir de déploiement.",
    "<b>Responsable de classe</b> : rôle étudiant habilité au suivi de cours et au passage en séance effectuée, strictement limité à son groupe d'inscription.",
    "<b>Emploi du temps individuels</b> : grille et relevé PDF par enseignant, avec bascule heures effectuées/planifiées et signature en deux emplacements.",
    "<b>Distribution Windows</b> : exécutable PyInstaller autonome avec base SQLite utilisateur et configuration locale préservée.",
])
tbl(["Domaine v1.4", "Évolution intégrée", "Impact architecture"], [
    ["Saisie des notes", "inclure_tous sur cinq endpoints ; sélecteur de session restauré", "Paramètre propagate du frontend au service de sélection des inscriptions"],
    ["Résultats", "Crédits hybrides UE/ECUE et réalignement des résultats verrouillés", "Logique centralisée dans notes_service, réutilisée par PDF et passages"],
    ["Vérification", "QR v1/v2 signé, endpoint public, page Flutter publique", "Nouveau flux stateless parallèle au domaine persistant"],
    ["Documents", "Ville de signature globale et date formatée", "Nouvelle clé Parametre exposée via /notes/signataires"],
    ["Exploitation", "synchroniser.ps1 en quatre sens", "Copie explicite hors API, avec confirmation et masquage des identifiants"],
    ["Responsable de classe", "rôle responsable_classe lié à utilisateur.etudiant_id", "Périmètre calculé depuis les inscriptions ; seules deux mutations API autorisées"],
    ["EDT individuels", "service edt_individuels + export PDF dédié", "Nouveaux endpoints /api/edt-individuels et /api/export/emplois-du-temps-individuels[/moi]"],
    ["Exécutable Windows", "PyInstaller --onefile, port automatique", "Distribution hors web, base SQLite sous %LOCALAPPDATA%\\CIAR-Mali"],
], colWidths=[3.6 * cm, 6.2 * cm, 7.2 * cm])

H2("1.2 Acteurs du système")
tbl(["Acteur / Rôle", "Description", "Principales responsabilités"], [
    ["Administrateur (admin)", "Privilèges complets", "Utilisateurs/rôles, référentiels, EDT, séances, notes, documents, surveillances, messagerie, historique des connexions, copie des bases."],
    ["Gestionnaire", "Gestion opérationnelle", "Référentiels, séances, notes, délibérations, documents, surveillances, messages. Pas de gestion des comptes."],
    ["Enseignant", "Compte lié à une fiche enseignant", "Mes cours, EDT, séances propres, suivi de cours, heures, relevé mensuel, saisie des notes de son périmètre, appels et absences."],
    ["Étudiant / lecteur", "Compte lié à une fiche étudiant", "EDT personnel et autres groupes du même niveau, notes/relevés, absences, messages, vérification publique d'un QR."],
    ["Responsable de classe", "Compte étudiant habilité, lié obligatoirement à une fiche étudiant", "Même consultation que le lecteur, limitée à son groupe ; plus « Suivi cours » et passage planifiée → effectuée. Aucune création, modification, suppression, verrouillage, annulation ou repassage en planifiée."],
    ["Superviseur", "Responsable des surveillances", "Consultation EDT, gestion/consultation des surveillances, messagerie."],
    ["Public non authentifié", "Lecteur d'un QR code", "Accès à la page publique via /app/?code=... et à l'endpoint GET /api/notes/verification sans jeton."],
], colWidths=[3.5 * cm, 4 * cm, 9.5 * cm])

H2("1.3 Périmètre technique hors champ")
bullets([
    "La vérification QR ne consulte pas la base : elle atteste de l'intégrité du document au moment de son émission, "
    "pas de l'actualité des notes.",
    "Il n'existe ni expiration ni liste de révocation des QR codes dans cette version. Un changement de SECRET_KEY invalide "
    "tous les codes antérieurs.",
    "La synchronisation n'est pas une réplication continue : chaque copie est explicite, confirmée et remplace la cible.",
    "Les supports de présentation, guides générés et sauvegardes locales ne font pas partie du miroir de déploiement.",
    "L'exécutable Windows est distribué depuis un dépôt séparé : il n'hérite pas automatiquement des comptes créés sur la production web.",
])
story.append(PageBreak())

# ------------------------------------------------------------------ 2
H("2. Architecture logicielle")
B(
    "L'application suit une architecture client–serveur en couches. Une interface web monopage en Flutter Web consomme "
    "une API REST FastAPI. Les routeurs exposent les cas d'utilisation, les services appliquent les règles métier, "
    "et SQLAlchemy assure la persistance. En production, un conteneur Docker unique sert l'API et les fichiers statiques "
    "de l'interface ; la base PostgreSQL managée est un service distinct."
)

H2("2.1 Vue en couches")
flow([
    ("Couche présentation — Flutter Web / Dart", [
        "Navigation par rôle (shell_page), AppState/Provider, pages métier, filtres partagés, grilles EDT, EDT individuels, formulaires.",
        "Appels HTTPS vers /api, téléchargements PDF/XLSX/CSV, page publique de vérification /app/?code=..., client de l'exécutable Windows.",
    ]),
    ("Couche API — FastAPI / Python", [
        "Routeurs : auth, crud, seances, edt_individuels, generation, heures, notes, imports, exports, notifications, surveillances, surveillants, dashboard.",
        "Validation Pydantic, dépendances d'authentification JWT, contrôle des rôles et des périmètres, y compris le groupe du responsable de classe.",
    ]),
    ("Couche métier — services Python", [
        "scheduler (génération EDT, conflits), notes_service (moyennes, crédits hybrides, délibérations, passages, statistiques).",
        "edt_individuels (rapport par enseignant), pdf_export (EDT individuels), verification (HMAC QR v1/v2), pdf_notes, heures (calculs mensuels).",
    ]),
    ("Couche données — SQLAlchemy", [
        "Modèles relationnels, contraintes d'intégrité, transactions, requêtes filtrées par périmètre.",
        "PostgreSQL/Neon en production ; SQLite en local ; MySQL local comme base de sauvegarde.",
    ]),
    ("Infrastructure — Docker / Render / Git", [
        "Image Docker unique, /app et /api, /api/sante, variables d'environnement, miroir GitHub public.",
        "Outils hors API : synchroniser.ps1, publier-miroir.ps1, frontend/build_web.ps1, PyInstaller/CIAR-Mali.spec.",
    ]),
], titre="Diagramme — architecture en couches (vue simplifiée)")

H2("2.2 Composants et responsabilités")
tbl(["Couche / Composant", "Technologie", "Responsabilités"], [
    ["Frontend", "Flutter Web (Dart)", "Interface en français, navigation par rôle, état global (AppState), filtres année/période/semestre, pages EDT/séances/heures/notes/documents, exports, page publique QR."],
    ["API / Contrôleurs", "FastAPI (Python)", "Routeurs REST, validation Pydantic, permissions par dépendances, endpoints publics ou protégés, réponses JSON et flux binaires."],
    ["Sécurité", "JWT, PBKDF2, HMAC-SHA256", " Authentification Bearer, hachage des mots de passe, contrôle de rôle, signature QR dérivée de SECRET_KEY, comparaison hmac.compare_digest."],
    ["Logique métier", "Services Python", "Génération EDT et conflits, calcul des notes et crédits hybrides, réalignement des résultats verrouillés, délibérations, passages, rapports PDF/XLSX."],
    ["Persistance", "SQLAlchemy + PostgreSQL/Neon", "Modèles, clés primaires/étrangères, unicités, transactions. Parametre stocke les signataires et la ville de signature."],
    ["Intégration données", "synchroniser.ps1 + migrer_donnees.py", "Copie ponctuelle et confirmée entre SQLite, MySQL local et Neon ; vidage puis recharge de la cible."],
    ["Déploiement", "Docker + Render + miroir Git", "Build web versionné, image conteneurisée, service Render, miroir public sans secrets, santé /api/sante."],
    ["Distribution locale", "PyInstaller --onefile", "CIAR-Mali.exe, port libre à partir de 8000, navigateur ouvert automatiquement, base SQLite sous %LOCALAPPDATA%\\CIAR-Mali, backend/app/config.py préservé."],
], colWidths=[3.4 * cm, 3.4 * cm, 10.2 * cm])

H2("2.3 Principes de conception")
bullets([
    "<b>Séparation des responsabilités</b> : UI, API, services métier et ORM sont découplés. Les règles sensibles sont côté serveur.",
    "<b>Sécurité par défaut</b> : endpoints protégés par JWT et rôles ; filtrage complémentaire par périmètre (étudiant, responsable de classe, enseignant, admin).",
    "<b>API stateless</b> : le jeton porte l'identité et le rôle ; le client conserve le jeton dans le navigateur.",
    "<b>Vérification autonome</b> : le QR est signé et vérifié sans base, avec acceptation simultanée des formats v1 et v2.",
    "<b>Intégrité des données</b> : unicités métier, clés étrangères, séances verrouillées/effectuées protégées, résultats verrouillés non écrasés.",
    "<b>Copie explicite</b> : aucune réplication continue ; toute copie remplace la cible après confirmation.",
    "<b>Déploiement reproductible</b> : Docker, build web versionné, configuration par variables d'environnement, miroir sans secret.",
])

H2("2.4 Modules backend et frontières")
tbl(["Module", "Chemin / préfixe", "Frontière"], [
    ["auth", "/api/auth", "Connexion, profil, mot de passe, mise à jour de derniere_connexion."],
    ["crud", "/api", "Référentiels, utilisateurs, historique des connexions."],
    ["seances", "/api/seances", "Séances, semaines/semestres accessibles, statut, verrouillage, suivi de cours, périmètre du responsable de classe."],
    ["edt_individuels", "/api/edt-individuels", "Rapport par enseignant ou pour l'enseignant connecté ; filtres année, période, semestre_numero et type."],
    ["generation", "/api/generer", "Génération automatique EDT et conflits."],
    ["heures", "/api/heures", "Suivi global et relevés mensuels, exports."],
    ["notes", "/api/notes", "Scolarité, saisie, résultats, jury, documents, signataires, vérification QR."],
    ["imports / exports", "/api/importer, /api/export", "Imports Excel, exports PDF/CSV/XLSX."],
    ["notifications", "/api/notifications", "Messagerie ciblée par rôles et accusés de lecture."],
    ["surveillances / surveillants", "/api/surveillances, /api/surveillants", "Examens et registre des surveillants."],
    ["dashboard", "/api/tableau-de-bord", "Indicateurs synthétiques selon rôle."],
], colWidths=[3.6 * cm, 5.2 * cm, 8.2 * cm])
story.append(PageBreak())

# ------------------------------------------------------------------ 3
H("3. Cas d'utilisation")
B(
    "La vue globale ci-dessous regroupe les acteurs et les cas d'utilisation principaux. Les tableaux suivants "
    "détaillent les cas par domaine, y compris les services introduits ou modifiés en v1.4."
)
use_case(
    [
        "Administrateur",
        "Gestionnaire",
        "Enseignant",
        "Étudiant / lecteur",
        "Responsable de classe",
        "Superviseur",
        "Public (QR)",
    ],
    [
        "S'authentifier ; changer son mot de passe",
        "Gérer comptes, rôles, référentiels et imports",
        "Générer l'EDT ; gérer séances et conflits",
        "Consulter EDT, heures et relevés mensuels",
        "Suivre le cours (chapitre/contenus)",
        "Marquer une séance effectuée (responsable, sa classe)",
        "Consulter / exporter un EDT individuel",
        "Saisir notes ; inclure tous en session 2",
        "Calculer résultats ; crédits hybrides",
        "Délibérer ; points jury ; passages",
        "Paramétrer signataires et ville de signature",
        "Produire relevés, PV, attestations, listes",
        "Faire l'appel ; consulter absences",
        "Gérer surveillances ; envoyer messages",
        "Vérifier un relevé par QR code (public)",
        "Copier ponctuellement les bases (exploitation)",
    ],
)
caption("Diagramme — cas d'utilisation global (vue simplifiée).")

H2("3.1 Cas transverses et nouveaux services")
tbl(["Cas d'utilisation", "Acteurs", "Description"], [
    ["S'authentifier", "Tous les comptes", "Connexion identifiant/mot de passe, émission JWT, mise à jour de derniere_connexion, chargement du profil et des référentiels."],
    ["Changer de mot de passe", "Tous les comptes", "Modification du mot de passe du compte connecté via l'API."],
    ["Consulter / gérer les messages", "Tous (lecture) ; admin/gestionnaire (envoi)", "Notifications ciblées par groupes de rôles, marquage lu/non lu, badge de non-lus."],
    ["Vérifier un relevé par QR", "Public non authentifié", "Scan du QR, ouverture de /app/?code=..., appel public GET /api/notes/verification, affichage d'un des trois états."],
    ["Paramétrer la signature", "Admin, gestionnaire", "Saisie des signataires relevé/PV/attestation et de la ville de signature dans Documents > Signataires."],
    ["Copier les bases", "Exploitation (script local)", "Copie ponctuelle dans quatre sens, confirmation OUI, cible vidée puis rechargée, identifiants masqués à l'écran."],
    ["Consulter l'historique des connexions", "Admin", "Dernières connexions avec identifiant, rôle et horodatage."],
    ["Suivre et clôturer un cours", "Responsable de classe", "Suivi chapitre/contenus et passage planifiée → effectuée pour les séances du groupe d'inscription ; aucun autre droit d'écriture."],
    ["Consulter un EDT individuel", "Admin/gestionnaire, enseignant", "Grille et relevé PDF d'un enseignant ; l'enseignant est forcé sur son propre identifiant via /moi."],
], colWidths=[4.2 * cm, 4 * cm, 8.8 * cm])

H2("3.2 Planification, EDT, heures et suivi de cours")
tbl(["Cas d'utilisation", "Acteurs", "Description"], [
    ["Gérer les référentiels", "Admin, gestionnaire", "CRUD départements, filières, niveaux, groupes, enseignants, salles, créneaux, semestres, UE/ECUE, affectations ; import Excel."],
    ["Générer l'EDT", "Admin, gestionnaire", "Placement des CM communs puis TD/TP, détection des conflits enseignant/salle/groupe, conservation des séances verrouillées."],
    ["Gérer les séances", "Admin, gestionnaire ; enseignant sur son périmètre", "Création, récurrence hebdomadaire, statut, verrouillage, feuille de présence, suppression. Les enseignants proposés dépendent du volume CM/TD/TP."],
    ["Consulter l'EDT", "Tous les rôles autorisés", "Grille par niveau/groupe/enseignant/salle ; vue « Général (tous) » ; parité impairs/pairs ; semaine courante ; export PDF."],
    ["Consulter l'EDT étudiant", "Étudiant", "Groupe d'inscription par défaut ; consultation des autres groupes du même niveau et de la même année, en lecture seule."],
    ["Suivre les heures", "Admin, gestionnaire, enseignant", "Heures planifiées/effectuées/restantes par ECUE, par semestre et par parité ; exports PDF/CSV avec matricule."],
    ["Consulter les relevés mensuels", "Admin, gestionnaire, enseignant", "Sélection mois/année, vue par enseignant ou synthèse, détail par ECUE, export XLSX réservé à admin/gestionnaire."],
    ["Enregistrer le suivi de cours", "Admin, gestionnaire ; enseignant propriétaire ; responsable de classe", "Formulaire chapitre/contenus enregistré sur la séance via POST /api/seances/{id}/suivi-cours."],
    ["Consulter l'EDT individuel", "Admin/gestionnaire ; enseignant dans Mon espace", "Filtres année/période/semestre_numero, heures effectuées ou planifiées (séances × 2 h), dates de semestre, signature et export PDF."],
], colWidths=[4 * cm, 4.3 * cm, 8.7 * cm])

H2("3.3 Notes, résultats, documents et administration")
tbl(["Cas d'utilisation", "Acteurs", "Description"], [
    ["Gérer étudiants et inscriptions", "Admin, gestionnaire", "CRUD étudiants, inscriptions par année/niveau/groupe, import de listes."],
    ["Configurer les évaluations", "Admin, gestionnaire", "Évaluations avec type, coefficient, barème, session, semestre et ECUE ; filtres semestre/année dans les options."],
    ["Saisir les notes", "Admin, gestionnaire, enseignant", "Saisie individuelle, masse, modèle XLSX et import. En session 2, filtre de rattrapage par défaut ou option inclure_tous."],
    ["Calculer résultats et crédits", "Admin, gestionnaire", "Moyennes ECUE/UE/semestre, points jury, crédits hybrides, statuts et décisions, réalignement des résultats verrouillés."],
    ["Délibérer et passer en classe supérieure", "Admin, gestionnaire", "Décisions et mentions, points jury, passage sur les deux semestres de l'année, listes et relevés de passage."],
    ["Produire les documents", "Admin, gestionnaire ; lecteur pour ses documents", "Relevés avec QR, PV, attestations, relevés de passage, liste des admis et rapport pédagogique. Ligne « Fait à &lt;ville&gt;, le &lt;date&gt; »."],
    ["Administrer les comptes", "Admin uniquement", "Création, modification, désactivation, suppression, comptes par défaut et attribution des rôles."],
], colWidths=[4.1 * cm, 4.2 * cm, 8.7 * cm])
story.append(PageBreak())

# ------------------------------------------------------------------ 4
H("4. Modèle de domaine")
B(
    "Le modèle de domaine est implémenté par les classes ORM de backend/app/models.py. Les vues ci-dessous sont "
    "simplifiées : elles mettent en évidence les entités, leurs attributs utiles et les relations porteuses des "
    "règles de la v1.4."
)

H2("4.1 Vue globale du domaine")
class_cards([
    ("Sécurité / comptes", [
        "Utilisateur : identifiant, role, actif, enseignant_id?, etudiant_id?, derniere_connexion",
        "Role : admin, gestionnaire, enseignant, lecteur, responsable_classe, superviseur",
        "Parametre : cle (PK), valeur — signataires, lieu_signature",
    ]),
    ("Référentiel académique", [
        "Departement, Filiere, Niveau, Groupe",
        "Enseignant : matricule, grade, heures_max",
        "Salle, Creneau (jour, debut, fin), Semestre (annee, dates, semaines)",
    ]),
    ("Programme", [
        "UE : code, credits, points_jury, niveaux mutualisés",
        "ECUE : code, credits, heures_cm/td/tp",
        "Affectation : volumes par enseignant/ECUE/groupe/semestre",
    ]),
    ("Planification", [
        "Seance : semaine, type, statut, verrouillee, chapitre, contenus",
        "seance_groupes : liaison M-N Séance/Groupe",
        "Conflits enseignant/salle/groupe",
    ]),
    ("Scolarité / notes", [
        "Etudiant, Inscription (annee, niveau, groupe)",
        "Evaluation (session), Note (valeur, absent)",
        "ResultatSemestre, Deliberation, PointJuryUE/ECUE",
    ]),
    ("Présence / examens / messages", [
        "Presence (seance, inscription)",
        "Surveillant, Surveillance, SurveillanceSurveillant",
        "Notification, NotificationLecture",
    ]),
], colonnes=2)
caption("Diagramme de classes — vue globale simplifiée.")

H2("4.2 Classes par domaine")
H2("4.2.1 Référentiel, ressources et comptes")
class_cards([
    ("Utilisateur", ["PK id ; identifiant (UQ)", "role, actif, derniere_connexion", "FK enseignant_id / etudiant_id (etudiant_id obligatoire si responsable_classe)"]),
    ("Parametre", ["PK cle ; valeur", "signataire_releve / pv / attestation", "lieu_signature (défaut Bamako)"]),
    ("Enseignant", ["PK id ; matricule (UQ), nom, prenom", "grade, statut, heures_max", "FK departement_id"]),
    ("Semestre", ["PK id ; nom, annee", "date_debut, date_fin, semaines, actif", "Pilote l'année des inscriptions éligibles"]),
    ("Departement / Filiere / Niveau / Groupe", ["Hiérarchie 1-N", "Groupe : UQ(niveau_id, nom)", "Groupe rattache inscriptions et séances"]),
    ("Salle / Creneau", ["Salle : nom (UQ), capacite, type", "Creneau : jour 0..5, debut, fin", "La durée dérive de debut/fin"]),
], colonnes=2)

H2("4.2.2 Programme, planification et suivi de cours")
class_cards([
    ("UE", ["PK id ; code, nom, credits, points_jury", "FK semestre/niveau/departement", "M-N Niveau via ue_niveaux"]),
    ("ECUE", ["PK id ; code, nom, credits", "heures_cm/td/tp, points_jury", "FK ue_id, semestre_id"]),
    ("Affectation", ["heures_cm/td/tp, cm_commun", "FK semestre/enseignant/ecue/groupe", "Filtre les enseignants par type de séance"]),
    ("Seance", ["PK id ; semaine, type_seance, statut", "verrouillee, notes, chapitre, contenus", "FK semestre/creneau/salle/enseignant/ecue/affectation", "M-N Groupe via seance_groupes"]),
    ("seance_groupes", ["PK(seance_id, groupe_id)", "Table de liaison M-N", "Supporte les CM mutualisés"]),
    ("SuiviCoursUpdate", ["Schéma Pydantic : chapitre, contenus", "Endpoint POST /seances/{id}/suivi-cours", "Enseignant limité à ses séances"]),
], colonnes=2)

H2("4.2.3 Scolarité, notes, résultats et signature")
class_cards([
    ("Etudiant", ["PK id ; matricule (UQ), identité", "FK filiere_id", "1-N Inscription"]),
    ("Inscription", ["annee, statut, date_inscription", "FK etudiant/niveau/groupe", "UQ(etudiant, annee, niveau)"]),
    ("Evaluation / Note", ["Evaluation : session, coefficient, note_max, semestre_id", "Note : valeur, absent, commentaire", "UQ(inscription, evaluation)"]),
    ("ResultatSemestre", ["moyenne, credits_obtenus/total, statut, decision, mention", "detail JSON, points_jury, verrouille", "UQ(inscription, semestre, session)"]),
    ("Deliberation / PointJury", ["Deliberation : decision, jury, date_decision", "PointJuryUE / PointJuryECUE : points par inscription", "Alimentent la moyenne jury et les crédits"]),
    ("Signataires / ville", ["Parametre : cle/valeur JSON", "SignatairesNotes : releve, pv, attestation, ville", "Ville lue par _ville_signature() dans pdf_notes"]),
], colonnes=2)

H2("4.2.4 QR, examens et messagerie")
class_cards([
    ("QR signé (non persisté)", [" Charge : m, n, s, a, e, v, c, t, d, g", "version v1 ou v2 ; HMAC-SHA256 tronqué", "Aucune table QR ; vérification sans base"]),
    ("Surveillant", ["Identité, matricule, fonction, actif", "Référentiel indépendant des enseignants"]),
    ("Surveillance", ["type_evaluation, duree_minutes, date_evaluation, salle", "FK ecue/semestre/niveau", "1-N SurveillanceSurveillant"]),
    ("SurveillanceSurveillant", ["Nom conservé", "FK surveillance_id", "FK enseignant_id ou surveillant_id"]),
    ("Notification", ["titre, message, cibles par rôle", "FK auteur_id", "1-N NotificationLecture"]),
    ("NotificationLecture", ["lu_le", "UQ(notification, utilisateur)", "Accusé de lecture par destinataire"]),
], colonnes=2)

H2("4.3 Relations et cardinalités clés")
tbl(["Relation", "Cardinalité", "Description v1.4"], [
    ["Utilisateur - Enseignant / Etudiant", "0..1 - 0..1", "Rattachement optionnel déterminant le périmètre ; etudiant_id devient obligatoire pour responsable_classe."],
    ["Departement - Filiere - Niveau - Groupe", "1-N", "Structuration hiérarchique ; le groupe porte les inscriptions et les séances."],
    ["UE - ECUE", "1-N", "Une UE est composée d'ECUE ; les crédits UE et ECUE alimentent la règle hybride."],
    ["UE - Niveau", "M-N", "Mutualisation via ue_niveaux ; le niveau principal est inclus."],
    ["Affectation", "N-1 vers semestre, enseignant, ECUE, groupe", "Volumes CM/TD/TP ; UQ(enseignant, ECUE, groupe) selon usage."],
    ["Seance - Groupe", "M-N", "Une séance peut concerner plusieurs groupes (CM commun)."],
    ["Seance - chapitre / contenus", "1-1 attributs", "Suivi de cours enregistré directement sur la séance."],
    ["Inscription - Note - Evaluation", "1-N / N-1", "Une note par couple inscription/évaluation ; session 1 ou 2."],
    ["ResultatSemestre - Parametre", "Lecture logique", "Les paramètres de calcul et la ville influencent le résultat/documents sans FK dédiée."],
    ["Parametre - documents", "1-N logique", "Une clé globale lieu_signature est lue à la génération de chaque PDF."],
    ["QR - base de données", "Aucune", "Le code contient les données signées ; aucune table ni FK n'est impliquée."],
    ["Notification - NotificationLecture", "1-N", "Messages ciblés par rôles et suivi de lecture."],
], colWidths=[4.6 * cm, 4 * cm, 8.4 * cm])

H2("4.4 Cycles de vie")
flow_horizontal([
    ("Séance", ["Créée", "Planifiée", "Effectuée", "Annulée"]),
    ("Résultat", ["En attente", "Rattrapage", "Validé / Ajourné", "Verrouillé"]),
    ("QR", ["Émis avec signature", "Scanné", "Authentique / Non vérifié", "Indisponible si serveur injoignable"]),
    ("Copie base", ["Choix du sens", "Confirmation OUI", "Cible vidée", "Recharge et vérification"]),
], titre="Diagramme d'états simplifié — séance, résultat, QR et copie")
bullets([
    "Une séance verrouillée est préservée lors de la génération ; une séance effectuée doit repasser en planifiée avant modification.",
    "Le responsable de classe ne peut effectuer que la transition planifiée → effectuée ; annulation et repassage en planifiée lui sont interdits par l'API.",
    "Un résultat verrouillé n'est pas recalculé automatiquement ; la règle de crédits hybrides peut seulement réaligner sa moyenne, "
    "sa mention et ses crédits à partir du détail déjà enregistré.",
    "Un QR v1 ou v2 reste vérifiable hors base tant que SECRET_KEY reste inchangée ; il n'a ni expiration ni révocation.",
    "Une copie de base remplace entièrement la cible : elle doit être confirmée et ne doit pas être confondue avec une sauvegarde automatique.",
])
story.append(PageBreak())

# ------------------------------------------------------------------ 5
H("5. Modèle de données")
B(
    "Le schéma relationnel est géré par SQLAlchemy dans backend/app/models.py. La base cible en production est "
    "PostgreSQL/Neon ; SQLite est utilisée en local et MySQL sert de base de sauvegarde copiée à la demande. "
    "Les clés primaires sont des entiers auto-incrémentés, sauf parametres.cle."
)

H2("5.1 Schéma relationnel simplifié")
class_cards([
    ("Référentiel", ["departements, filieres, niveaux, groupes", "salles, creneaux, semestres", "enseignants"]),
    ("Programme / EDT", ["ues, ecues, ue_niveaux, affectations", "seances, seance_groupes", "champs chapitre et contenus sur seances"]),
    ("Scolarité / notes", ["etudiants, inscriptions", "evaluations, notes, points_jury_ue/ecue", "resultats_semestre, deliberations"]),
    ("Suivi / examens", ["presences", "surveillants, surveillances, surveillance_surveillants"]),
    ("Comptes / messages", ["utilisateurs, notifications, notification_lectures", "derniere_connexion sur utilisateurs"]),
    ("Paramètres", ["parametres(cle, valeur)", "signataire_releve, signataire_pv, signataire_attestation", "lieu_signature"]),
], colonnes=2)
caption("Schéma relationnel simplifié — regroupement par domaine. Aucune table QR : le code est autonome.")

H2("5.2 Tables par domaine")
H2("5.2.1 Référentiel académique et ressources")
tbl(["Table", "Colonnes principales / clés", "Relations"], [
    ["departements", "PK id ; code (UQ), nom, chef, email", "1-N filieres, enseignants, ues"],
    ["filieres", "PK id ; code (UQ), nom ; FK departement_id", "N-1 departement ; 1-N niveaux"],
    ["niveaux", "PK id ; nom, ordre ; FK filiere_id", "1-N groupes ; M-N ues"],
    ["groupes", "PK id ; nom, effectif ; FK niveau_id ; UQ(niveau_id, nom)", "1-N inscriptions, affectations ; M-N seances"],
    ["enseignants", "PK id ; matricule (UQ), nom, prenom, email, grade, statut, heures_max ; FK departement_id", "1-N affectations, seances"],
    ["salles", "PK id ; nom (UQ), batiment, capacite, type_salle", "1-N seances"],
    ["creneaux", "PK id ; jour (0=lundi..5=samedi), debut, fin, libelle ; UQ(jour, debut)", "1-N seances"],
    ["semestres", "PK id ; nom, annee, date_debut, date_fin, semaines, actif", "1-N ues, seances, evaluations, resultats, surveillances"],
], colWidths=[3.2 * cm, 8 * cm, 5.8 * cm])

H2("5.2.2 Programme, affectations et planification")
tbl(["Table", "Colonnes principales / clés", "Relations"], [
    ["ues", "PK id ; code, nom, credits, points_jury ; FK semestre_id, niveau_id, departement_id ; UQ(code, semestre)", "1-N ecues ; M-N niveaux"],
    ["ue_niveaux", "PK(ue_id, niveau_id)", "Liaison M-N UE/Niveau"],
    ["ecues", "PK id ; code, nom, credits, points_jury, heures_cm/td/tp ; FK ue_id, semestre_id ; UQ(code, semestre)", "1-N affectations, seances, evaluations"],
    ["affectations", "PK id ; heures_cm/td/tp, cm_commun ; FK semestre_id, enseignant_id, ecue_id, groupe_id", "Charge pédagogique par semestre"],
    ["seances", "PK id ; semaine, type_seance, statut, verrouillee, notes, <b>chapitre</b>, <b>contenus</b>, cree_le ; FK semestre_id, creneau_id, salle_id, enseignant_id, ecue_id, affectation_id", "M-N groupes ; 1-N presences ; suivi cours"],
    ["seance_groupes", "PK(seance_id, groupe_id)", "Liaison M-N Séance/Groupe"],
], colWidths=[3.2 * cm, 8.4 * cm, 5.4 * cm])

H2("5.2.3 Scolarité, notes et résultats")
tbl(["Table", "Colonnes principales / clés", "Relations"], [
    ["etudiants", "PK id ; matricule (UQ), prenom, nom, sexe, date/lieu naissance, contact ; FK filiere_id", "1-N inscriptions"],
    ["inscriptions", "PK id ; annee, statut, date_inscription ; FK etudiant_id, niveau_id, groupe_id ; UQ(etudiant, annee, niveau)", "1-N notes, resultats, points jury, presences"],
    ["evaluations", "PK id ; nom, type_evaluation, coefficient, note_max, date_evaluation, session ; FK ecue_id, semestre_id", "1-N notes ; filtre semestre/session"],
    ["notes", "PK id ; valeur, absent, commentaire, maj_le ; FK inscription_id, evaluation_id ; UQ(inscription, evaluation)", "Valeur ramenée sur 20 selon note_max"],
    ["points_jury_ue / points_jury_ecue", "PK id ; points, maj_le ; FK inscription_id, ue_id ou ecue_id ; UQ par cible", "Points complémentaires du jury"],
    ["resultats_semestre", "PK id ; session, moyenne, credits_obtenus/total, points_jury, statut, decision, mention, detail(JSON), verrouille, calcule_le ; UQ(inscription, semestre, session)", "1-N deliberations ; crédits hybrides"],
    ["deliberations", "PK id ; decision, commentaire, jury, date_decision ; FK resultat_id", "Décision finale de jury"],
    ["presences", "PK id ; present, commentaire, maj_le ; FK seance_id, inscription_id ; UQ(seance, inscription)", "Feuille de présence d'une séance appelée"],
], colWidths=[3.6 * cm, 8.2 * cm, 5.2 * cm])

H2("5.2.4 Examens, comptes, messages et paramètres")
tbl(["Table", "Colonnes principales / clés", "Relations"], [
    ["surveillants", "PK id ; identité, matricule, fonction, telephone, email, observation, actif", "Référentiel indépendant"],
    ["surveillances", "PK id ; type_evaluation, duree_minutes, date_evaluation, session, salle ; FK ecue_id, semestre_id, niveau_id", "1-N surveillance_surveillants"],
    ["surveillance_surveillants", "PK id ; nom conservé ; FK surveillance_id, enseignant_id?, surveillant_id?", "Affectation souple d'un surveillant"],
    ["utilisateurs", "PK id ; identifiant (UQ), mot_de_passe_hash, nom_complet, role, actif, cree_le, <b>derniere_connexion</b> ; FK enseignant_id?, etudiant_id?", "Périmètre dérivé du rôle et des rattachements ; etudiant_id requis pour responsable_classe"],
    ["notifications", "PK id ; titre, message, cibles par rôle, cree_le ; FK auteur_id", "1-N notification_lectures"],
    ["notification_lectures", "PK id ; lu_le ; UQ(notification, utilisateur)", "Accusé de lecture"],
    ["parametres", "PK cle ; valeur (texte/JSON)", "Compensations, pondérations, sessions, passage, signataires et <b>lieu_signature</b>"],
], colWidths=[3.6 * cm, 8.4 * cm, 5 * cm])

H2("5.3 Contraintes, énumérations et paramètres")
bullets([
    "<b>Unicité</b> : identifiants, codes, matricules et emails selon les entités ; note par inscription+évaluation, présence par séance+inscription, "
    "résultat par inscription+semestre+session, affectation par enseignant+ECUE+groupe.",
    "<b>Références</b> : suppressions en cascade sur les compositions ; mise à NULL lorsque l'entité référencée reste informative "
    "(salle d'une séance, rattachements d'utilisateur).",
    "<b>Règles métier</b> : séance effectuée protégée, séance verrouillée conservée à la génération, résultat verrouillé non recalculé "
    "automatiquement, crédits réalignés seulement à partir du détail enregistré.",
    "<b>Année</b> : les inscriptions éligibles à un semestre sont filtrées par Inscription.annee = Semestre.annee ; la saisie enseignante "
    "est limitée à l'année universitaire courante.",
])
tbl(["Élément", "Valeurs / conventions", "Usage"], [
    ["Rôles", "admin, gestionnaire, enseignant, lecteur, responsable_classe, superviseur", "Contrôle d'accès ; lecteur et responsable_classe sont des comptes étudiants."],
    ["Jour de créneau", "0=lundi ... 5=samedi", "Date de séance = semestre.date_debut + (semaine-1)*7 + jour."],
    ["Type de séance", "CM, TD, TP", "Filtre les enseignants selon le volume d'affectation."],
    ["Statut séance", "planifiee, effectuee, annulee", "Une séance effectuée est protégée contre modification directe."],
    ["type_emploi (EDT individuel)", "effectuees (défaut), planifiees", "planifiees = séances non annulées × 2 h, sans tenir compte de Seance.duree."],
    ["periode", "impairs, pairs ou semestre_numero 1..10", "Le filtre numérique est normalisé puis transmis comme semestre_numero."],
    ["Session", "1 (normale), 2 (rattrapage)", "Clé du filtre de rattrapage et du paramètre inclure_tous."],
    ["inclure_tous", "booléen, défaut false", "En session 2, lève le filtre et affiche tous les inscrits de l'année du semestre."],
    ["Statut résultat", "En attente, Validé, Partiellement validé, Rattrapage, Ajourné", "Synthèse calculée/délibérée du semestre."],
    ["lieu_signature", "texte, défaut Bamako", "Clé globale de Parametre ; ligne « Fait à &lt;ville&gt;, le &lt;date&gt; » sur les documents."],
    ["APP_BASE_URL", "variable d'environnement (nom seul)", "Racine publique utilisée dans l'URL des QR codes."],
], colWidths=[3.5 * cm, 5.2 * cm, 8.3 * cm])
story.append(PageBreak())

# ------------------------------------------------------------------ 6
H("6. Flux et règles clés de la v1.5")

H2("6.1 Authentification et périmètre")
sequence(
    ["Client Flutter", "API /auth", "Base / Sécurité", "API /crud"],
    [
        ("Client Flutter", "API /auth", "POST /api/auth/connexion {identifiant, mot de passe}"),
        ("API /auth", "Base / Sécurité", "Vérification du hash PBKDF2 et du compte actif"),
        ("Base / Sécurité", "API /auth", "Utilisateur + rôle + rattachements"),
        ("API /auth", "Base / Sécurité", "Mise à jour de utilisateur.derniere_connexion (UTC)"),
        ("API /auth", "Client Flutter", "JWT (sub, rôle, expiration) + profil"),
        ("Client Flutter", "API /auth", "Requêtes suivantes : Authorization: Bearer &lt;jeton&gt;"),
        ("Admin", "API /crud", "GET /api/utilisateurs/historique-connexions"),
    ],
    titre="Séquence — authentification, JWT et traçabilité",
)
bullets([
    "Les rôles et rattachements déterminent le périmètre : étudiant sur ses inscriptions, responsable de classe sur son groupe d'inscription, "
    "enseignant sur ses affectations/séances, administration sur l'ensemble.",
    "Les contrôles UI ne remplacent pas les contrôles API : le backend refuse un groupe du mauvais niveau, une évaluation hors année courante "
    "ou une séance appartenant à un autre enseignant.",
])

H2("6.2 EDT, séances et suivi de cours")
flow([
    ("Résolution du contexte", [
        "Étudiant : inscription de référence de l'année courante ou dernière inscription ; groupe d'inscription par défaut.",
        "Enseignant : mode Mes cours, filtre Groupe = Tous ou groupe spécifique ; le semestre s'adapte au groupe.",
        "Parité courante : impairs de septembre à janvier, pairs ensuite ; semaines calculées depuis semestre.date_debut.",
    ]),
    ("Chargement et affichage", [
        "GET /api/seances et /api/seances/semestres ; agrégation multi-semestres avec déduplication.",
        "Semaine par défaut : semaine civile courante, sinon première semaine contenant des séances.",
        "Recherche client-side multi-champs, compteur X / Y, barre de défilement verticale et bouton Réinitialiser.",
    ]),
    ("Actions sur une séance", [
        "Feuille de présence, statut, verrouillage, modification ou suppression selon rôle et statut.",
        "Bouton « Suivi cours » : chapitre et contenus enregistrés via POST /api/seances/{id}/suivi-cours.",
        "Enseignant : uniquement ses séances ; admin/gestionnaire : toutes les séances de leur périmètre.",
        "Responsable de classe : suivi cours et POST /seances/{id}/statut avec statut=effectuee, uniquement pour son groupe.",
    ]),
], titre="Flux — EDT étudiant, Mes cours, Séances et suivi de cours")

H2("6.3 Session 2 et inclure_tous")
sequence(
    ["Client / saisie", "API /notes", "Base / notes_service"],
    [
        ("Client / saisie", "API /notes", "GET /notes/saisie?evaluation_id&amp;inclure_tous"),
        ("API /notes", "Base / notes_service", "_inscriptions_ecue(ecue, session=2, inclure_tous)"),
        ("Base / notes_service", "API /notes", "inclure_tous=false : évalués en session 1, moyenne < 10, UE non validée"),
        ("Base / notes_service", "API /notes", "inclure_tous=true : tous les inscrits des niveaux de l'UE, année du semestre"),
        ("API /notes", "Client / saisie", "Grille, compteur et pastille « Tous les étudiants » si actif"),
        ("Client / saisie", "API /notes", "POST /notes/saisie?inclure_tous ; liste d'autorisation contrôlée"),
        ("Client / saisie", "API /notes", "Modèles et import : /saisie/modele, /documents/modele-saisie, /saisie/importer"),
    ],
    titre="Séquence — sélection des étudiants en session 2",
)
warn(
    "Une absence en session 1 compte comme une évaluation existante. Le mode inclure_tous est un choix explicite : "
    "il peut enregistrer une note de session 2 pour un étudiant ayant déjà validé l'UE."
)

H2("6.4 Crédits hybrides")
flow([
    ("Situation UE", [
        "La moyenne d'UE après points jury est calculée pour chaque UE du semestre.",
        "Avec compensation_ecue=false, tous les ECUE doivent aussi être >= 10 pour valider l'UE.",
    ]),
    ("Règle de crédits", [
        "UE Validée : l'UE apporte tous ses crédits.",
        "UE non validée : seuls les ECUE dont le statut est Validé apportent leurs crédits.",
    ]),
    ("Réalignement", [
        "realigner_resultats_verrouilles() lit le détail JSON enregistré.",
        "Moyenne, mention et credits_obtenus sont réalignés ; décision et verrou restent inchangés.",
    ]),
    ("Consommation", [
        "Résultats semestriels, statistiques, passages (mode dettes), PV, listes d'admis et rapport pédagogique.",
    ]),
], titre="Flux — calcul et réalignement des crédits")
tbl(["Situation", "Crédits obtenus", "Composant"], [
    ["UE validée", "Credits prévus pour l'UE", "resultat_inscription() / _credits_valides_enregistres()"],
    ["UE non validée, ECUE validés", "Somme des crédits des ECUE validés", "resultat_inscription()"],
    ["Résultat verrouillé", "Réalignement depuis le détail, sans changement de décision", "realigner_resultats_verrouilles()"],
], colWidths=[4.4 * cm, 6.2 * cm, 6.4 * cm])

H2("6.5 QR : émission et vérification")
sequence(
    ["Générateur PDF", "Relevé PDF", "Public / Flutter", "API /verification"],
    [
        ("Générateur PDF", "Relevé PDF", "construire_code() : 10 champs signés, version v2 compact (v1 accepté)"),
        ("Générateur PDF", "Relevé PDF", "HMAC-SHA256 avec sous-clé dérivée de SECRET_KEY, tronqué à 18 octets"),
        ("Générateur PDF", "Relevé PDF", "QrCodeWidget ReportLab inséré sur le relevé ; URL {racine}/app/?code=..."),
        ("Public / Flutter", "API /verification", "Lecture de ?code= au démarrage, GET /api/notes/verification?code=..."),
        ("API /verification", "Public / Flutter", "HTTP 200 + valide=true et données signées, ou valide=false + message"),
        ("Public / Flutter", "Public / Flutter", "Affichage : Relevé authentique / Relevé non vérifié / Application indisponible"),
    ],
    titre="Séquence — émission, scan et vérification du QR",
)
tbl(["État affiché", "Condition", "Signification"], [
    ["Relevé authentique", "valide: true", "Signature valide ; données signées affichées : étudiant, matricule, semestre, session, moyenne, crédits, décision, date d'émission."],
    ["Relevé non vérifié", "valide: false (HTTP 200)", "Code invalide, altéré ou non reconnu comme un relevé CIAR-Mali."],
    ["Application indisponible", "Exception réseau / ApiException", "Serveur injoignable ; bouton Réessayer."],
], colWidths=[4 * cm, 4.2 * cm, 8.8 * cm])
warn(
    "La vérification est stateless : elle ne consulte pas la base et reste valable même si les notes ont changé ensuite. "
    "Elle prouve l'intégrité du relevé émis, pas l'actualité des données. Si SECRET_KEY change, tous les codes antérieurs deviennent invalides."
)

H2("6.6 Ville de signature")
flow([
    ("Paramétrage", [
        "Documents > Signataires : trois blocs signataires et champ unique « Ville de signature ».",
        "PUT /api/notes/signataires avec SignatairesNotes {releve, pv, attestation, ville}.",
    ]),
    ("Persistance", [
        "enregistrer_signataires() stocke JSON dansParametre ; clé lieu_signature.",
        "Valeur vide ou absente : repli sur Bamako (LIEU_SIGNATURE_DEFAUT).",
    ]),
    ("Rendu PDF", [
        "_ville_signature() lit la clé ; _date_signature() compose « Fait à &lt;ville&gt;, le JJ mois AAAA ».",
        "Applicable au relevé, PV, attestation, relevé récapitulatif de passage et liste des admis.",
    ]),
], titre="Flux — ville de signature globale")

H2("6.7 Heures mensuelles et copie des bases")
flow_horizontal([
    ("Relevé mensuel", ["Mois/année choisis", "Date réelle des séances", "Cumul par ECUE", "Export XLSX admin/gestionnaire"]),
    ("Copie SQLite/MySQL", ["Sens choisi", "Confirmation OUI", "Cible vidée", "Recharge puis contrôle"]),
    ("Copie Neon", ["DATABASE_URL lue localement", "Identifiants masqués", "Remplacement cible", "Vérification lignes/paramètre"]),
], titre="Flux — heures mensuelles et synchronisation")
tbl(["Sens", "Source -> Cible", "Usage"], [
    ["sqlite-vers-mysql", "SQLite local -> MySQL local", "Mettre à jour la sauvegarde MySQL."],
    ["mysql-vers-sqlite", "MySQL local -> SQLite local", "Rapatrier la sauvegarde vers la base locale."],
    ["sqlite-vers-neon", "SQLite local -> Neon", "Publier une copie locale vers la production."],
    ["neon-vers-sqlite", "Neon -> SQLite local", "Rapatrier la production vers la base locale."],
], colWidths=[4.2 * cm, 6.3 * cm, 6.5 * cm])
tip("Pour aligner les trois bases sur la production : Neon -> SQLite puis SQLite -> MySQL. Vérifier après copie le nombre de lignes et un paramètre connu, par exemple lieu_signature.")

H2("6.8 Délibération, passage et documents")
sequence(
    ["Utilisateur", "API /notes", "notes_service", "Générateur PDF"],
    [
        ("Utilisateur", "API /notes", "POST /notes/resultats/calculer puis /deliberations"),
        ("API /notes", "notes_service", "Moyennes ECUE/UE/semestre, crédits hybrides, points jury"),
        ("notes_service", "API /notes", "ResultatSemestre mis à jour sauf verrouillage"),
        ("Utilisateur", "API /notes", "GET /notes/passages (année, mode, seuil dettes)"),
        ("API /notes", "notes_service", "resultats_passage() avec realignement des verrouillés"),
        ("Utilisateur", "Générateur PDF", "Relevé, PV, attestation, passage, liste des admis, rapport pédagogique"),
        ("Générateur PDF", "Utilisateur", "PDF avec « Fait à &lt;ville&gt;, le &lt;date&gt; » ; QR sur le relevé"),
    ],
    titre="Séquence — calcul, délibération, passage et documents",
)

H2("6.9 Emploi du temps individuels et exécutable Windows")
sequence(
    ["Client Flutter", "API /edt-individuels", "Service edt_individuels", "Générateur PDF"],
    [
        ("Client Flutter", "API /edt-individuels", "GET /api/edt-individuels ou /moi (enseignant connecté)"),
        ("Client Flutter", "API /edt-individuels", "annee, periode, semestre_numero, type=effectuees|planifiees, enseignant_id?"),
        ("API /edt-individuels", "Service edt_individuels", "normaliser_periode puis rapport_edt_individuels ; /moi force identifiant_enseignant_connecte()"),
        ("Service edt_individuels", "Générateur PDF", "rapport avec dates de semestre, volumes ECUE, groupe et signature"),
        ("Générateur PDF", "Client Flutter", "Un seul PDF global ou une page pour l'export enseignant"),
    ],
    titre="Séquence — emplois du temps individuels et export PDF",
)
tbl(["Élément", "Règle technique", "Effet utilisateur"], [
    ["Périmètre /moi", "enseignant_seul + identifiant_enseignant_connecte()", "Aucun collègue visible depuis Mon espace."],
    ["Heures planifiées", "Séances non annulées × 2 h", "Indépendant de Seance.duree et des heures effectuées."],
    ["Créneau PDF", "code ECUE, intitulé + volume, « Niveau . Code Filière », groupe", "Contexte complet directement dans la grille."],
    ["Signature", "deux emplacements, haut/bas de page", "« Signature de l'enseignant » à gauche, signature à droite."],
    ["Exécutable", "PyInstaller --onefile, backend/app/config.py préservé", "CIAR-Mali.exe autonome, SQLite dans %LOCALAPPDATA%\\CIAR-Mali."],
], colWidths=[3.3 * cm, 7 * cm, 6.7 * cm])
warn("L'exécutable et la production web ont des bases distinctes : un compte créé sur le web n'existe pas automatiquement dans l'exécutable, et inversement.")
story.append(PageBreak())

# ------------------------------------------------------------------ 7
H2("6.5 Mises à jour v1.5")
story.append(Paragraph(
    "Les évolutions suivantes sont intégrées sans modifier le rendu global des documents existants :",
    styles["Body"]
))
story.append(bullets([
    "<b>Attestations de charges d'enseignement :</b> endpoints /api/heures/attestations (liste), /api/heures/attestations/{enseignant_id}/pdf et /docx (Word réservé admin/gestionnaire). Paramètres annee et parite (impairs|pairs) pour filtrer les semestres (1,3,5,7,9) ou (2,4,6,8,10).",
    "<b>Calcul des charges :</b> agrégation par enseignant/ECUE sur séances non annulées (CM/TD/TP effectués, total effectué), filtrée par année/parité.",
    "<b>QR code / vérification :</b> QR code signé HMAC sur l'attestation de charges PDF (même mécanisme que les relevés). /api/notes/verification + page Flutter de vérification rendus génériques (relevé ou attestation de charges), compatibilité anciens QR.",
    "<b>Séances annulées :</b> endpoints /api/notes/seances-annulees et /api/notes/seances-annulees/detail (admin/gestionnaire global, enseignant limité à son périmètre).",
    "<b>Documents diplôme :</b> export CSV éligibles + statistiques ; éligibilité sur résultats validés (session 2 incluse) avec règle L3 ingénieur (S5/S6).",
    "<b>Frontend :</b> menus Attestations (sous relevés mensuels des heures) et Séances annulées (sous Séances) ; emploi du temps enseignant sous Mes cours.",
]))
story.append(sp())

H("7. API et permissions")
B(
    "L'API REST est exposée sous /api avec documentation OpenAPI sous /docs. Toutes les routes sont protégées par JWT "
    "sauf GET /api/notes/verification et les fichiers statiques servis sous /app. Les réponses binaires (PDF, XLSX, CSV) "
    "sont produites côté serveur."
)

H2("7.1 Routeurs et endpoints")
tbl(["Routeur / domaine", "Endpoints principaux", "Rôles typiques"], [
    ["Auth (/auth)", "POST /connexion ; GET /moi ; POST /mot-de-passe", "Tous les comptes authentifiés."],
    ["Référentiels (/api)", "CRUD /departements, /filieres, /niveaux, /groupes, /salles, /creneaux, /semestres, /enseignants, /ues, /ecues ; /utilisateurs/historique-connexions", "Admin/gestionnaire ; historique admin seul."],
    ["Séances (/seances)", "GET/POST /seances ; GET/PUT/DELETE /seances/{id} ; /reguliere ; /{id}/verrouiller ; /{id}/statut ; <b>/{id}/suivi-cours</b> ; /semaines ; /semestres", "Admin/gestionnaire ; enseignant sur ses séances ; responsable de classe sur son groupe pour suivi et statut effectuée."],
    ["EDT individuels (/edt-individuels)", "GET <b>/edt-individuels</b> ; GET <b>/edt-individuels/moi</b>", "Admin/gestionnaire ; enseignant connecté pour /moi."],
    ["Génération (/generer)", "POST /generer", "Admin/gestionnaire."],
    ["Heures (/heures)", "GET /heures ; /heures/global ; <b>/mensuel</b> ; <b>/mensuel/export</b>", "Admin/gestionnaire ; enseignant pour son relevé mensuel."],
    ["Notes — saisie", "GET/POST /notes/saisie ; /saisie/modele ; /documents/modele-saisie ; <b>/saisie/importer</b> ; /saisie/importer-ecues", "Admin/gestionnaire ; enseignant sur son périmètre et année courante."],
    ["Notes — référentiel", "CRUD /notes/etudiants, /inscriptions, /evaluations ; GET /notes/evaluations?semestre_id&amp;session", "Admin/gestionnaire ; enseignant limité à ses ECUE."],
    ["Notes — résultats", "POST /resultats/calculer ; GET /resultats ; points-jury ; délibérations ; passages", "Admin/gestionnaire."],
    ["Notes — documents", "GET /documents/releve, /pv, /attestation, /passages, /rapport-pedagogique ; GET/PUT <b>/signataires</b>", "Admin/gestionnaire ; lecteur pour ses documents ; signataires en lecture pour tout utilisateur authentifié."],
    ["Notes — vérification", "GET <b>/notes/verification?code=...</b>", "<b>Public</b> : aucun JWT, aucune base, HTTP 200 dans tous les cas."],
    ["Présences / absences", "GET/POST /notes/presences ; GET /notes/absences ; /notes/absences/detail", "Enseignant (appel/périmètre) ; étudiant (ses absences) ; admin/gestionnaire."],
    ["Surveillances", "CRUD /surveillants ; CRUD /surveillances ; statistiques/import/export", "Admin/gestionnaire/superviseur."],
    ["Imports / exports", "GET/POST /importer/... ; GET /export/... ; <b>/export/emplois-du-temps-individuels[/moi]</b>", "Admin/gestionnaire ; export enseignant en une page via /moi."],
    ["Notifications", "GET /notifications ; POST /notifications ; marquage lu", "Envoi admin/gestionnaire ; lecture pour tous."],
    ["Système", "GET /api/sante ; interface statique /app/", "Public."],
], colWidths=[3.6 * cm, 8.3 * cm, 5.1 * cm])

H2("7.2 Endpoints introduits ou modifiés en v1.4")
tbl(["Méthode / chemin", "Paramètres", "Effet"], [
    ["GET /api/notes/saisie", "evaluation_id, inclure_tous", "Grille de saisie ; population de session 2 élargie si inclure_tous=true."],
    ["POST /api/notes/saisie", "inclure_tous ; corps {evaluation_id, notes}", "Enregistrement avec contrôle de la liste d'autorisation."],
    ["GET /api/notes/saisie/modele", "evaluation_id, inclure_tous", "Modèle XLSX d'une évaluation."],
    ["GET /api/notes/documents/modele-saisie", "semestre_id, niveau_id?, session, inclure_tous", "Classeur complet ; suffixe _tous si option active."],
    ["POST /api/notes/saisie/importer", "evaluation_id, inclure_tous ; fichier", "Import avec le même filtre d'autorisation que la saisie."],
    ["POST /api/seances/{id}/suivi-cours", "corps {chapitre, contenus}", "Mise à jour du suivi de cours ; enseignant sur sa séance, responsable de classe sur son groupe."],
    ["GET /api/edt-individuels", "annee, periode, semestre_numero, type, enseignant_id", "Rapport agrégé ; admin/gestionnaire ; un seul PDF côté export."],
    ["GET /api/edt-individuels/moi", "annee, periode, semestre_numero, type", "Rapport de l'enseignant connecté uniquement."],
    ["GET /api/export/emplois-du-temps-individuels[/moi]", "mêmes filtres", "PDF global en une page par enseignant, ou PDF enseignant en une page."],
    ["GET /api/heures/mensuel", "mois, annee, enseignant_id?", "Synthèse mensuelle ; enseignant forcé sur son identifiant."],
    ["GET /api/heures/mensuel/export", "mois, annee, enseignant_id?", "Export XLSX réservé à admin/gestionnaire."],
    ["GET /api/notes/signataires", "aucun", "Lecture des signataires et de la ville (utilisateur authentifié)."],
    ["PUT /api/notes/signataires", "SignatairesNotes avec ville", "Écriture réservée à admin/gestionnaire."],
    ["GET /api/notes/verification", "code", "Endpoint public ; valide true/false, toujours HTTP 200."],
    ["GET /api/notes/evaluations", "semestre_id?, ecue_id?, session?", "Filtre semestre ; enseignant limité à ses ECUE."],
], colWidths=[5.4 * cm, 5.1 * cm, 6.5 * cm])

H2("7.3 Matrice des permissions")
tbl(["Fonction / domaine", "Admin", "Gestionnaire", "Enseignant", "Étudiant", "Responsable", "Superviseur"], [
    ["Authentification / profil", "Oui", "Oui", "Oui", "Oui", "Oui", "Oui"],
    ["Comptes et rôles", "Gestion", "Non", "Non", "Non", "Non", "Non"],
    ["Référentiels", "Gestion", "Gestion", "Lecture limitée", "Non", "Non", "Lecture limitée"],
    ["EDT et génération", "Gestion", "Gestion", "Lecture (ses cours)", "Lecture", "Lecture (sa classe)", "Lecture"],
    ["Séances et suivi cours", "Gestion", "Gestion", "Ses séances", "Lecture", "Suivi cours + effectuée (sa classe)", "Lecture"],
    ["Heures et relevés mensuels", "Oui + export", "Oui + export", "Ses heures", "Non", "Non", "Non"],
    ["Saisie notes / session 2", "Gestion", "Gestion", "Périmètre + année courante", "Non", "Non", "Non"],
    ["Résultats / délibérations / passages", "Gestion", "Gestion", "Non", "Lecture de ses résultats", "Lecture de ses résultats", "Non"],
    ["Documents et signataires", "Production + paramétrage", "Production + paramétrage", "Selon périmètre", "Ses documents / lecture signataires", "Ses documents / lecture signataires", "Non"],
    ["Vérification QR", "Public", "Public", "Public", "Public", "Public", "Public"],
    ["Présences / absences", "Gestion", "Gestion", "Appel + consultation", "Ses absences", "Ses absences", "Non"],
    ["Surveillances", "Gestion", "Gestion", "Non", "Non", "Non", "Gestion/consultation"],
    ["Messagerie", "Envoi + lecture", "Envoi + lecture", "Lecture", "Lecture", "Lecture", "Lecture"],
    ["Copie des bases", "Script local", "Script local", "Non", "Non", "Non", "Non"],
], colWidths=[4.1 * cm, 1.7 * cm, 1.9 * cm, 2 * cm, 1.8 * cm, 2.9 * cm, 2.6 * cm])

H2("7.4 Règles de périmètre détaillées")
bullets([
    "<b>Étudiant / lecteur</b> : groupe d'inscription par défaut ; autres groupes autorisés seulement s'ils appartiennent au même niveau "
    "et à la même année d'inscription ; notes, documents et absences limités à sa fiche.",
    "<b>Enseignant</b> : Mes cours et statistiques limités à ses affectations ; création/modification de séance réservée à admin/gestionnaire, "
    "mais suivi de cours, présence et statut autorisés sur ses propres séances ; saisie des notes limitée à l'année universitaire courante.",
    "<b>Admin/gestionnaire</b> : accès large mais règles métier conservées (séances effectuées, résultats verrouillés, confirmation de copie).",
    "<b>Responsable de classe</b> : rôle <b>responsable_classe</b> obligatoirement lié à utilisateur.etudiant_id. Le périmètre est le groupe d'inscription de la fiche étudiante, "
    "CM mutualisés inclus lorsqu'ils portent ce groupe. Seules deux mutations sont autorisées : suivi cours et passage planifiee → effectuee. "
    "Création, modification, suppression, verrouillage, annulation et repassage en planifiee sont refusés par l'API.",
    "<b>Emploi du temps individuels</b> : la vue admin/gestionnaire accepte un enseignant explicite ; /moi force l'identifiant de l'enseignant connecté. "
    "Les filtres annee, periode (impairs/pairs) et semestre_numero sont normalisés côté backend.",
    "<b>Exécutable Windows</b> : base SQLite locale distincte de Neon ; aucun compte n'est partagé automatiquement entre les deux environnements. "
    "Le fichier backend/app/config.py du dépôt de l'exécutable est préservé à chaque reconstruction.",
    "<b>Public</b> : seul le code QR signé est exposé ; aucun identifiant, aucune donnée de la base et aucun secret ne sont transmis.",
])
story.append(PageBreak())

# ------------------------------------------------------------------ 8
H("8. Déploiement, sécurité et exploitation")

H2("8.1 Architecture de déploiement")
flow_horizontal([
    ("Poste de travail", ["Flutter / Git", "build_web.ps1", "Supports locaux non commités"]),
    ("Dépôt de travail", ["origin/main", "Code + build/web", "Aucun secret versionné"]),
    ("Miroir public", ["traored/ciar-mali", "Snapshot HEAD sans historique", "Publication contrôlée"]),
    ("Render", ["Service Docker ciar-mali", "/app + /api/sante", "Déploiement manuel possible"]),
    ("Données", ["Neon PostgreSQL", "SQLite local / exécutable", "MySQL sauvegarde"]),
], titre="Diagramme — flux de déploiement et de données")
tbl(["Composant", "Rôle", "Détails"], [
    ["Frontend compilé", "Interface utilisateur", "Flutter Web compilé dans frontend/build/web et servi sous /app/ par FastAPI (StaticFiles)."],
    ["API FastAPI", "Backend applicatif", "Point d'entrée backend/app/main.py ; santé /api/sante ; documentation /docs ; redirection / vers /app/."],
    ["Base PostgreSQL (Neon)", "Persistance en production", "Connexion via DATABASE_URL ; base managée distincte du conteneur."],
    ["Render (Docker)", "Hébergement", "Service ciar-mali, runtime docker, healthCheckPath /api/sante, déploiement depuis le miroir."],
    ["Miroir GitHub", "Distribution du code", "Dépôt public traored/ciar-mali alimenté par unsnapshot propre du HEAD ; aucun fichier non commité."],
    ["Bases locales", "Travail et sauvegarde", "SQLite backend/edt.db ; MySQL local edt_backup ; copies ponctuelles via synchroniser.ps1."],
    ["Exécutable Windows", "Distribution hors web", "CIAR-Mali.exe (PyInstaller --onefile) issu du dépôt traored/Projet-gestionUniversitaire ; port libre à partir de 8000, navigateur ouvert automatiquement, base sous %LOCALAPPDATA%\\CIAR-Mali, backend/app/config.py préservé."],
], colWidths=[4 * cm, 4 * cm, 9 * cm])

H2("8.2 Configuration et sécurité")
tbl(["Variable / mécanisme", "Rôle (valeur non divulguée)"], [
    ["DATABASE_URL", "Connexion à la base de données (Neon en production)."],
    ["SECRET_KEY", "Signature des jetons JWT et clé mère de la sous-clé HMAC des QR codes."],
    ["TOKEN_EXPIRATION_MINUTES", "Durée de validité d'un jeton de session."],
    ["CORS_ORIGINS", "Origines autorisées à appeler l'API."],
    ["APP_BASE_URL", "Racine publique utilisée pour construire l'URL des QR codes."],
    ["RENDER_API_KEY", "Clé locale facultative pour déclencher un déploiement depuis publier-miroir.ps1."],
], colWidths=[6 * cm, 11 * cm])
bullets([
    "Mots de passe hachés (PBKDF2-HMAC-SHA256) ; autorisation par JWT Bearer ; contrôle de rôle et de périmètre côté API.",
    "Signature QR : HMAC-SHA256 avec sous-clé dérivée de SECRET_KEY, comparaison en temps constant, formats v1 et v2 acceptés.",
    "Aucun secret, identifiant, URL privée ou mot de passe dans les documents, captures, dépôt ou miroir.",
    "Pour l'exécutable Windows, le hash SHA256 attendu de backend/app/config.py est 4BF51E1FDBB4892F339E12C7341C4B2BB768CDF9C79F6F6352F523D0B2FEA11B : le fichier n'est jamais écrasé lors d'une mise à jour.",
    "Le Dockerfile retire la base de démo et le fichier d'environnement local de l'image.",
    "Le miroir refuse toute publication si git status n'est pas propre et pousse uniquement le contenu versionné de HEAD.",
])

H2("8.3 Sauvegarde et copie à la demande")
B(
    "synchroniser.ps1 est l'outil de référence. Il accepte quatre sens, affiche la source et la cible avec identifiants masqués, "
    "demande la saisie de OUI, puis appelle python -m outils.migrer_donnees --vider depuis le dossier backend. La cible est "
    "entièrement remplacée. Le mot de passe MySQL est saisi de manière interactive et n'est jamais écrit ni journalisé."
)
tbl(["Point de procédure", "Règle"], [
    ["Commande", "powershell -ExecutionPolicy Bypass -File .\\synchroniser.ps1 -Sens &lt;sens&gt;"],
    ["Sens disponibles", "sqlite-vers-mysql ; mysql-vers-sqlite ; sqlite-vers-neon ; neon-vers-sqlite"],
    ["Confirmation", "Saisie obligatoire de OUI, sauf option -Forcer explicite."],
    ["Cible SQLite", "Arrêter le serveur local avant la copie."],
    ["Sauvegarde préalable", "Responsabilité externe : sauvegarde Neon ou copie locale explicite avant écrasement."],
    ["Vérification après copie", "Nombre de tables/lignes et valeur d'un paramètre connu (par exemple lieu_signature)."],
], colWidths=[4.6 * cm, 12.4 * cm])
warn("Une copie n'est pas une réplication continue. Ne pas lancer une copie dont la cible est la production sans confirmation explicite et sauvegarde préalable.")

H2("8.4 Procédure de publication")
flow([
    ("Vérifications locales", [
        "dart analyze sur les fichiers Dart modifiés ; py_compile sur les modules Python modifiés.",
        "Tests manuels ciblés : étudiant, enseignant, admin/gestionnaire, QR public et exports.",
    ]),
    ("Build et commit", [
        "Recompiler le web après tout changement Flutter : flutter build web --release --base-href /app/.",
        "Commiter le code et frontend/build/web ; ne pas committer .env, bases, guides générés ou supports vidéo.",
    ]),
    ("Push et miroir", [
        "Pousser origin/main ; publier le miroir avec publier-miroir.ps1 si le flux du projet le prévoit.",
        "Le miroir exige un arbre de travail propre et pousse un snapshot unique sans historique.",
    ]),
    ("Exécutable Windows", [
        "Reconstruire CIAR-Mali.exe avec PyInstaller --onefile après tout changement destiné au poste local.",
        "Copier les fichiers requis sans remplacer backend/app/config.py ; contrôler son hash SHA256 attendu.",
        "Tester /api/sante, /app/ et un parcours responsable sur un port libre, puis committer dist/CIAR-Mali.exe avec git add -f dans le dépôt dédié.",
    ]),
    ("Déploiement Render", [
        "Déclenchement automatique si configuré, sinon déploiement manuel depuis le tableau de bord Render.",
        "Vérifier /api/sante, /app/, /docs et un parcours critique après déploiement.",
    ]),
], titre="Flux — mise en production")

H2("8.5 Observabilité et maintenance")
bullets([
    "Logs applicatifs Render pour le diagnostic ; endpoint /api/sante pour la disponibilité.",
    "Contrôle post-copie : nombre de tables et de lignes, paramètre lieu_signature, présence des données de production.",
    "Contrôle post-déploiement : connexion, EDT, séances, saisie notes, génération d'un relevé avec QR et vérification publique.",
    "En cas de changement de SECRET_KEY, prévenir que les QR codes émis auparavant ne sont plus vérifiables.",
])

H2("8.6 Exécutable Windows et dépôt dédié")
B(
    "Le dépôt traored/Projet-gestionUniversitaire publie CIAR-Mali.exe pour un poste Windows non-informaticien. "
    "L'exécutable est produit avec PyInstaller en mode « un seul fichier » : il embarque le backend, le frontend compilé "
    "et les dépendances nécessaires. Aucun Python, serveur ou moteur de base de données n'est à installer."
)
tbl(["Élément", "Règle d'exploitation", "Contrôle"], [
    ["Démarrage", "Double-clic sur CIAR-Mali.exe ; navigateur ouvert automatiquement.", "Adresse exacte affichée dans la console."],
    ["Port", "Premier port libre à partir de 8000.", "Test /api/sante et /app/ sur le port affiché."],
    ["Données", "SQLite utilisateur dans %LOCALAPPDATA%\\CIAR-Mali\\edt.db.", "Hors du dossier temporaire d'extraction ; données conservées après mise à jour."],
    ["Configuration", "backend/app/config.py du dépôt de l'exécutable préservé.", "SHA256 attendu : 4BF51E1FDBB4892F339E12C7341C4B2BB768CDF9C79F6F6352F523D0B2FEA11B."],
    ["Compte responsable", "Créé dans la base locale de test ou d'utilisation.", "Lié obligatoirement à une fiche étudiant ; aucun compte de démonstration supplémentaire."],
    ["Base partagée", "DATABASE_URL dans l'environnement si l'on souhaite viser une base distante.", "Sans variable, l'exécutable reste autonome avec sa SQLite locale."],
], colWidths=[3.2 * cm, 7.2 * cm, 6.6 * cm])
warn("Les bases de l'exécutable et de la production web sont distinctes. Ne pas utiliser la base du dépôt web pour valider l'exécutable, et ne jamais consigner de mot de passe dans un support partagé.")
story.append(PageBreak())

# ------------------------------------------------------------------ 9
H("9. Annexes")

H2("9.1 Inventaire API détaillé")
tbl(["Zone", "Opérations", "Particularités v1.4"], [
    ["Auth", "POST /auth/connexion ; GET /auth/moi ; POST /auth/mot-de-passe", "derniere_connexion mise à jour au succès."],
    ["Utilisateurs", "CRUD /utilisateurs ; POST /comptes-par-defaut ; GET /historique-connexions", "Historique réservé à l'administrateur."],
    ["Référentiels", "CRUD departements, filieres, niveaux, groupes, salles, creneaux, semestres, enseignants, ues, ecues, affectations", "Volumes CM/TD/TP utilisés par la création de séance."],
    ["Séances", "CRUD ; /reguliere ; /verrouiller ; /statut ; /presences ; /suivi-cours ; /semaines ; /semestres", "chapitre/contenus ; enseignant propriétaire autorisé sur suivi et présence ; responsable limité au suivi et au statut effectuée de son groupe."],
    ["Génération", "POST /generer", "Conflits ; séances verrouillées conservées."],
    ["Heures", "GET /heures ; /heures/global ; /mensuel ; /mensuel/export", "Export XLSX mensuel admin/gestionnaire."],
    ["EDT individuels", "GET /edt-individuels ; GET /edt-individuels/moi ; /export/emplois-du-temps-individuels[/moi]", "Filtres annee, periode, semestre_numero et type ; un seul PDF global, une page pour l'export enseignant."],
    ["Notes - base", "CRUD etudiants, inscriptions, evaluations ; GET /evaluations", "Filtre semestre/session ; enseignant limité à ses ECUE."],
    ["Notes - saisie", "GET/POST /saisie ; /saisie/modele ; /documents/modele-saisie ; /saisie/importer ; /saisie/importer-ecues", "inclure_tous sauf sur import-ecues ; année courante pour l'enseignant."],
    ["Notes - calcul", "POST /resultats/calculer ; GET /resultats ; points-jury ; deliberations ; passages", "Crédits hybrides et réalignement des verrouillés."],
    ["Notes - documents", "Relevés, PV, attestations, passages, liste des admis, rapport pédagogique ; GET/PUT /signataires", "Ville de signature globale ; QR sur le relevé."],
    ["Notes - vérification", "GET /verification?code=...", "Public ; sans base ; HTTP 200 avec valide true ou false."],
    ["Présences", "GET/POST /presences ; GET /absences ; /absences/detail", "Une absence n'est comptée que si un appel a été enregistré."],
    ["Surveillances", "CRUD surveillants et surveillances ; statistiques ; import/export", "Rôle superviseur."],
    ["Notifications", "GET/POST /notifications ; marquage lu", "Ciblage par rôles ; badge de non-lus."],
    ["Système", "GET /api/sante ; /app/", "Public."],
], colWidths=[3.4 * cm, 7.8 * cm, 5.8 * cm])

H2("9.2 Paramètres et règles de calcul")
tbl(["Clé Parametre", "Effet"], [
    ["compensation_ecue", "Autorise la compensation entre ECUE d'une même UE."],
    ["compensation_inter_ue", "Autorise la compensation entre UE au niveau du semestre."],
    ["ponderation_ecue", "Moyenne d'UE pondérée par crédits/coefficients, sinon moyenne simple."],
    ["coefficient_devoir / coefficient_examen", "Poids des évaluations dans la moyenne d'ECUE."],
    ["session2_mode", "examen_remplace, meilleure_note ou meilleure_moyenne (défaut)."],
    ["passage_mode / passage_moyenne / passage_seuil_dettes", "Règles de passage en classe supérieure."],
    ["signataire_releve / signataire_pv / signataire_attestation", "Blocs prénom-nom, grade et fonction des documents."],
    ["lieu_signature", "Ville globale des documents ; défaut Bamako."],
], colWidths=[6.2 * cm, 10.8 * cm])
bullets([
    "Note d'évaluation : valeur numérique ou absent, ramenée sur 20 selon note_max.",
    "Moyenne ECUE : évaluations pondérées, avec règle de session 2 configurée.",
    "Moyenne UE : agrégation des ECUE, avec compensation et pondération selon paramètres.",
    "Crédits : UE validée -> crédits UE ; sinon somme des crédits ECUE validés.",
    "Résultat verrouillé : décision conservée ; moyenne, mention et crédits réalignés depuis le détail.",
    "Passage : évaluation sur les deux semestres de l'année selon mode moyenne ou dettes.",
    "Documents : ville et date de signature globales ; QR signé uniquement sur le relevé de notes.",
])

H2("9.3 Checklist de vérification v1.5")
tbl(["Vérification", "Résultat attendu"], [
    ["Session 2 avec inclure_tous=false", "Seuls les étudiants en rattrapage de l'UE apparaissent."],
    ["Session 2 avec inclure_tous=true", "Tous les inscrits de l'année du semestre apparaissent ; pastille « Tous les étudiants »."],
    ["Crédits après validation UE", "Crédits complets de l'UE portés sur le résultat et les documents."],
    ["Crédits avec ECUE validés seulement", "Somme des crédits ECUE validés."],
    ["QR valide", "« Relevé authentique » avec huit champs signés affichés."],
    ["QR modifié", "HTTP 200, valide=false, « Relevé non vérifié »."],
    ["Serveur injoignable", "« Application indisponible » avec bouton Réessayer."],
    ["Ville de signature", "« Fait à &lt;ville&gt;, le &lt;date&gt; » sur les cinq types de documents concernés."],
    ["Suivi cours", "Chapitre et contenus enregistrés et relayés dans Séances et EDT."],
    ["Relevé mensuel", "Sélection mois/année, cumul par ECUE, export XLSX admin/gestionnaire."],
    ["Copie Neon -> SQLite -> MySQL", "Même nombre de tables/lignes et même ville de signature."],
    ["Responsable sans fiche étudiant", "HTTP 400 à la création ; aucun compte enregistré."],
    ["Responsable hors groupe", "HTTP 403 ou liste vide ; aucune séance d'un autre groupe modifiable."],
    ["Responsable : annuler, repasser en planifiée ou verrouiller", "Refus API dans tous les cas."],
    ["EDT individuel /moi", "Uniquement l'enseignant connecté ; export PDF d'une page."],
    ["EDT individuel global", "Un seul PDF toutes pages ; heures planifiées = séances non annulées × 2 h."],
    ["Exécutable Windows", "CIAR-Mali.exe démarre sur un port libre, /api/sante et /app/ répondent, données dans %LOCALAPPDATA%\\CIAR-Mali\\edt.db."],
], colWidths=[6.2 * cm, 10.8 * cm])

H2("9.4 Glossaire")
tbl(["Terme", "Signification"], [
    ["ECUE", "Élément constitutif d'une unité d'enseignement."],
    ["UE", "Unité d'enseignement, composée d'ECUE et porteuse de crédits."],
    ["Session 1 / 2", "Session normale / session de rattrapage."],
    ["inclure_tous", "Option qui lève le filtre de rattrapage en session 2."],
    ["Crédits hybrides", "Crédits UE si l'UE est validée, sinon crédits des ECUE validés."],
    ["HMAC", "Code d'authentification de message à clé secrète, utilisé ici en SHA-256 tronqué."],
    ["Stateless", "Sans état serveur : la vérification QR ne consulte ni session ni base."],
    ["Périmètre", "Ensemble des données qu'un rôle est autorisé à voir ou modifier."],
    ["Responsable de classe", "Compte utilisateur lié à une fiche étudiant, habilité au suivi cours et au passage en effectuée pour son groupe."],
    ["EDT individuel", "Grille et relevé PDF d'un enseignant, avec bascule heures effectuées/planifiées."],
    ["Exécutable autonome", "CIAR-Mali.exe généré par PyInstaller, sans installation de Python ni de serveur."],
    ["Copie ponctuelle", "Remplacement explicite et confirmé d'une base cible par une source."],
    ["Miroir", "Dépôt public de déploiement alimenté par un snapshot propre du dépôt de travail."],
], colWidths=[4.2 * cm, 12.8 * cm])

sp(0.3)
story.append(
    HRFlowable(width="100%", thickness=0.8,
               color=colors.HexColor("#CCCCCC"), spaceBefore=8, spaceAfter=8)
)
story.append(
    Paragraph(
        "<i>Fin du document — Version 1.5, Décembre 2026. Les diagrammes sont des vues simplifiées destinées à la "
        "compréhension architecturale. Le code source, notamment backend/app/models.py, backend/app/routers/, "
        "backend/app/notes_service.py, backend/app/verification.py et synchroniser.ps1, fait foi pour le détail exhaustif.</i>",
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
    title="CIAR-Mali - Conception architecturale et détaillée v1.5",
    author="CIAR-Mali",
)
doc.build(story, onFirstPage=page_cover, onLaterPages=page_suivantes)
import shutil
shutil.copyfile(SORTIE, SORTIE_RACINE)
print("Conception generee :", SORTIE)
print("Copie racine :", SORTIE_RACINE)
