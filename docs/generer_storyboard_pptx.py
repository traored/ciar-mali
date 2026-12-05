"""Génère le diaporama PPTX du storyboard vidéo CIAR-Mali.

Source : docs/presentation-video-ciar-mali.md
Sortie : storyboard-video-ciar-mali.pptx (à la racine du projet)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

BASE = Path(__file__).resolve().parent
SOURCE = BASE / "presentation-video-ciar-mali.md"
SORTIE = (
    Path(sys.argv[1]).resolve()
    if len(sys.argv) > 1
    else BASE.parent / "storyboard-video-ciar-mali.pptx"
)

BLEU_NUIT = RGBColor(0x0E, 0x1B, 0x35)
BLEU = RGBColor(0x1E, 0x3A, 0x8A)
BLEU_CLAIR = RGBColor(0x3B, 0x5B, 0xDB)
TEAL = RGBColor(0x0D, 0x94, 0x88)
AMBRE = RGBColor(0xD9, 0x77, 0x06)
VERT = RGBColor(0x16, 0xA3, 0x4A)
FOND = RGBColor(0xF4, 0xF6, 0xFB)
CARTE = RGBColor(0xFF, 0xFF, 0xFF)
BORDURE = RGBColor(0xE2, 0xE8, 0xF0)
TEXTE = RGBColor(0x0F, 0x17, 0x2A)
TEXTE_DOUX = RGBColor(0x64, 0x74, 0x8B)
BLANC = RGBColor(0xFF, 0xFF, 0xFF)

POLICE = "Segoe UI"
LARGEUR = Inches(13.333)
HAUTEUR = Inches(7.5)


def minutes(valeur: str) -> int:
    trouve = re.search(r"(\d+):(\d{2})", valeur)
    if not trouve:
        return 0
    return int(trouve.group(1)) * 60 + int(trouve.group(2))


def lire_source() -> tuple[list[dict], list[dict]]:
    lignes = SOURCE.read_text(encoding="utf-8").splitlines()

    chapitres: list[dict] = []
    for index, ligne in enumerate(lignes):
        entete = re.match(r"^###\s+\[([^\]]+)\]\s+(.+)$", ligne.strip())
        if not entete:
            continue
        plage, titre = entete.groups()
        debut, fin = [minutes(part.strip()) for part in re.split(r"[–-]", plage)]
        paragraphe: list[str] = []
        curseur = index + 1
        while curseur < len(lignes):
            suivant = lignes[curseur]
            if suivant.startswith("### ") or suivant.startswith("## "):
                break
            if suivant.strip():
                paragraphe.append(suivant.strip())
            curseur += 1
        chapitres.append(
            {
                "debut": debut,
                "fin": fin,
                "plage": plage.strip(),
                "titre": titre.strip(),
                "voix": " ".join(paragraphe),
            }
        )

    plans: list[dict] = []
    for ligne in lignes:
        if not ligne.startswith("|"):
            continue
        if not re.search(r"\d+:\d{2}[–-]\d+:\d{2}", ligne):
            continue
        cellules = [cellule.strip() for cellule in ligne.strip().strip("|").split("|")]
        if len(cellules) < 6:
            continue
        temps, ecran, action, visible, voix, notes = cellules[:6]
        debut = minutes(temps)
        chapitre = next(
            (c for c in chapitres if c["debut"] <= debut < c["fin"]),
            chapitres[0] if chapitres else {"titre": "Général", "voix": ""},
        )
        plans.append(
            {
                "temps": temps,
                "debut": debut,
                "chapitre": chapitre["titre"],
                "ecran": ecran,
                "action": action,
                "visible": visible,
                "voix": voix,
                "notes": notes,
                "script": chapitre["voix"],
            }
        )
    return chapitres, plans


def rectangle(diapo, x, y, w, h, couleur, arrondi=True, contour=None):
    forme = diapo.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if arrondi else MSO_SHAPE.RECTANGLE,
        Inches(x), Inches(y), Inches(w), Inches(h),
    )
    forme.fill.solid()
    forme.fill.fore_color.rgb = couleur
    if contour is None:
        forme.line.fill.background()
    else:
        forme.line.color.rgb = contour
        forme.line.width = Pt(0.75)
    if arrondi:
        try:
            forme.adjustments[0] = 0.08
        except (IndexError, AttributeError):
            pass
    return forme


def texte(
    diapo, x, y, w, h, contenu, taille=16, couleur=TEXTE, gras=False,
    align=PP_ALIGN.LEFT, ancrage=MSO_ANCHOR.TOP, marge=0.06, interligne=1.05,
):
    boite = diapo.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    cadre = boite.text_frame
    cadre.clear()
    cadre.word_wrap = True
    cadre.margin_left = Inches(marge)
    cadre.margin_right = Inches(marge)
    cadre.margin_top = Inches(marge)
    cadre.margin_bottom = Inches(marge)
    cadre.vertical_anchor = ancrage
    for index, ligne in enumerate(str(contenu).split("\n")):
        paragraphe = cadre.paragraphs[0] if index == 0 else cadre.add_paragraph()
        paragraphe.text = ligne
        paragraphe.alignment = align
        paragraphe.line_spacing = interligne
        paragraphe.space_after = Pt(2)
        paragraphe.font.name = POLICE
        paragraphe.font.size = Pt(taille)
        paragraphe.font.bold = gras
        paragraphe.font.color.rgb = couleur
    return boite


def notes(diapo, contenu: str):
    diapo.notes_slide.notes_text_frame.text = contenu


def diapo_vide(presentation):
    return presentation.slides.add_slide(presentation.slide_layouts[6])


def fond_clair(diapo):
    rectangle(diapo, 0, 0, 13.333, 7.5, FOND, arrondi=False)


def en_tete(diapo, titre: str, sous_titre: str = "", numero: str = ""):
    rectangle(diapo, 0, 0, 13.333, 1.05, BLEU_NUIT, arrondi=False)
    rectangle(diapo, 0, 1.05, 13.333, 0.04, TEAL, arrondi=False)
    texte(diapo, 0.45, 0.16, 10.8, 0.45, titre, 23, BLANC, True)
    if sous_titre:
        texte(diapo, 0.47, 0.63, 10.8, 0.3, sous_titre, 12, RGBColor(0xBF, 0xD2, 0xF5))
    if numero:
        texte(
            diapo, 11.75, 0.28, 1.1, 0.4, numero, 12,
            RGBColor(0xBF, 0xD2, 0xF5), False, PP_ALIGN.RIGHT,
        )


def carte_tableau(diapo, x, y, w, h, titre, contenu, couleur, taille=15):
    rectangle(diapo, x, y, w, h, CARTE, contour=BORDURE)
    rectangle(diapo, x, y, 0.07, h, couleur, arrondi=False)
    texte(diapo, x + 0.2, y + 0.14, w - 0.35, 0.3, titre, 11, couleur, True)
    texte(diapo, x + 0.2, y + 0.52, w - 0.38, h - 0.65, contenu, taille, TEXTE)


def diapositive_titre(presentation):
    diapo = diapo_vide(presentation)
    rectangle(diapo, 0, 0, 13.333, 7.5, BLEU_NUIT, arrondi=False)
    rectangle(diapo, 0, 0, 0.18, 7.5, TEAL, arrondi=False)
    texte(diapo, 0.9, 0.85, 9, 0.4, "SCRIPT + STORYBOARD", 14, TEAL, True)
    texte(diapo, 0.85, 1.45, 11.4, 1.1, "CIAR-Mali", 54, BLANC, True)
    texte(
        diapo, 0.9, 2.55, 11.2, 0.65,
        "Présentation vidéo de l’application", 27,
        RGBColor(0xDB, 0xE7, 0xFF),
    )
    rectangle(diapo, 0.9, 3.55, 3.1, 0.55, BLEU, arrondi=True)
    texte(diapo, 1.05, 3.66, 2.8, 0.32, "Durée : 9 min 20", 14, BLANC, True)
    rectangle(diapo, 4.15, 3.55, 7.9, 0.55, RGBColor(0x16, 0x2B, 0x4F), arrondi=True)
    texte(
        diapo, 4.32, 3.66, 7.55, 0.32,
        "Publics : administration · enseignants · étudiants · grand public",
        13, RGBColor(0xDB, 0xE7, 0xFF),
    )
    texte(
        diapo, 0.9, 4.55, 11.2, 0.5,
        "ciar-mali.onrender.com/app/", 20, TEAL, True,
    )
    texte(
        diapo, 0.9, 6.45, 11.2, 0.4,
        "Source : docs/presentation-video-ciar-mali.md", 12,
        RGBColor(0x93, 0xA8, 0xC8),
    )
    notes(
        diapo,
        "Bienvenue dans le storyboard de la vidéo de présentation de CIAR-Mali. "
        "Chaque diapositive correspond à un plan de tournage : l’écran à montrer, "
        "l’action à réaliser, le texte visible et un extrait de narration. "
        "Le script complet est repris dans les notes de narration.",
    )


def diapositive_mode_emploi(presentation):
    diapo = diapo_vide(presentation)
    fond_clair(diapo)
    en_tete(
        diapo,
        "Comment utiliser ce storyboard",
        "Du script texte à la vidéo en 3 étapes",
        "02",
    )
    etapes = [
        (
            "1 — Lire le script",
            "Ouvrir docs/presentation-video-ciar-mali.md. La partie 1 contient la narration à dire ; la partie 2 détaille les 23 plans.",
            TEAL,
        ),
        (
            "2 — Ouvrir le PPTX",
            "Ouvrir storyboard-video-ciar-mali.pptx dans PowerPoint, puis Affichage > Notes pour lire la narration intégrale sous chaque plan.",
            BLEU,
        ),
        (
            "3 — Tourner plan par plan",
            "Garder le diaporama sur un écran et CIAR-Mali sur l’autre. Lancer avec F5, utiliser le mode Présentateur et suivre l’ordre des slides.",
            AMBRE,
        ),
    ]
    for index, (titre, contenu, couleur) in enumerate(etapes):
        x = 0.55 + index * 4.15
        rectangle(diapo, x, 1.55, 3.95, 3.85, CARTE, contour=BORDURE)
        rectangle(diapo, x, 1.55, 3.95, 0.09, couleur, arrondi=False)
        rectangle(diapo, x + 0.25, 1.9, 0.62, 0.62, couleur, arrondi=True)
        texte(
            diapo, x + 0.3, 2.03, 0.52, 0.32, str(index + 1), 18, BLANC, True, PP_ALIGN.CENTER
        )
        texte(diapo, x + 0.25, 2.75, 3.45, 0.55, titre, 16, TEXTE, True)
        texte(diapo, x + 0.25, 3.45, 3.45, 1.65, contenu, 14, TEXTE_DOUX)

    rectangle(diapo, 0.55, 5.7, 12.2, 0.95, RGBColor(0xE8, 0xEE, 0xF8), contour=BORDURE)
    texte(diapo, 0.8, 5.85, 2.6, 0.25, "LECTURE DES TIMES", 11, BLEU, True)
    texte(
        diapo,
        0.8,
        6.16,
        11.7,
        0.35,
        "5:30–6:30 = de 5 min 30 s à 6 min 30 s  ·  Durée totale : 9 min 20  ·  Les notes contiennent la narration intégrale.",
        13,
        TEXTE,
    )
    notes(
        diapo,
        "Cette slide explique comment utiliser le storyboard. Lire d’abord le fichier Markdown "
        "pour comprendre le fil, puis ouvrir le PPTX et afficher le volet Notes. "
        "Pendant le tournage, suivre les slides dans l’ordre en gardant l’application ouverte sur le second écran.",
    )


def diapositive_vue_ensemble(presentation, chapitres):
    diapo = diapo_vide(presentation)
    fond_clair(diapo)
    en_tete(diapo, "Vue d’ensemble du film", "9 chapitres · 9 min 20", "03")
    y = 1.45
    for index, chapitre in enumerate(chapitres):
        colonne = 0 if index < 5 else 1
        ligne = index if index < 5 else index - 5
        x = 0.55 + colonne * 6.35
        hauteur = 1.0
        rectangle(diapo, x, y + ligne * 1.08, 5.95, hauteur, CARTE, contour=BORDURE)
        rectangle(
            diapo, x + 0.12, y + ligne * 1.08 + 0.12, 1.55, 0.36,
            TEAL if colonne == 0 else BLEU, arrondi=True,
        )
        texte(
            diapo, x + 0.2, y + ligne * 1.08 + 0.18, 1.4, 0.24,
            chapitre["plage"].replace(" ", ""), 11, BLANC, True, PP_ALIGN.CENTER,
        )
        texte(
            diapo, x + 1.85, y + ligne * 1.08 + 0.14, 3.9, 0.72,
            chapitre["titre"], 15, TEXTE, True, ancrage=MSO_ANCHOR.MIDDLE,
        )
    notes(
        diapo,
        "Le film suit neuf chapitres : ouverture, besoin, connexion et rôles, "
        "pilotage administratif, emploi du temps, séances, enseignants et suivi de cours, "
        "évaluations et résultats, relevés mensuels des heures, puis conclusion.",
    )


def diapositive_plan(presentation, plan, numero, total):
    diapo = diapo_vide(presentation)
    fond_clair(diapo)
    rectangle(diapo, 0, 0, 13.333, 1.05, BLEU_NUIT, arrondi=False)
    rectangle(diapo, 0, 1.05, 13.333, 0.04, TEAL, arrondi=False)
    rectangle(diapo, 0.45, 0.24, 1.75, 0.55, TEAL, arrondi=True)
    texte(
        diapo, 0.55, 0.35, 1.55, 0.3,
        plan["temps"].replace(" ", ""), 13, BLANC, True, PP_ALIGN.CENTER,
    )
    texte(diapo, 2.4, 0.18, 9.0, 0.45, plan["chapitre"], 22, BLANC, True)
    texte(
        diapo, 2.42, 0.63, 9.0, 0.3,
        f"Plan {numero - 3:02d} sur {total - 6:02d}", 11,
        RGBColor(0xBF, 0xD2, 0xF5),
    )
    texte(
        diapo, 11.85, 0.28, 1.0, 0.4, f"{numero:02d} / {total:02d}", 11,
        RGBColor(0xBF, 0xD2, 0xF5), False, PP_ALIGN.RIGHT,
    )

    carte_tableau(diapo, 0.5, 1.35, 3.95, 3.0, "ÉCRAN / PLAN", plan["ecran"], TEAL, 15)
    carte_tableau(diapo, 4.6, 1.35, 3.95, 3.0, "ACTION À L’ÉCRAN", plan["action"], BLEU, 14.5)
    carte_tableau(diapo, 8.7, 1.35, 4.15, 3.0, "TEXTE VISIBLE", plan["visible"], AMBRE, 14)

    rectangle(diapo, 0.5, 4.55, 12.35, 1.42, CARTE, contour=BORDURE)
    rectangle(diapo, 0.5, 4.55, 0.07, 1.42, BLEU_NUIT, arrondi=False)
    texte(diapo, 0.72, 4.68, 6, 0.28, "VOIX OFF — EXTRAIT", 11, BLEU_NUIT, True)
    texte(diapo, 0.72, 5.02, 11.85, 0.82, plan["voix"], 14.5, TEXTE)

    rectangle(diapo, 0.5, 6.12, 12.35, 0.88, RGBColor(0xE8, 0xEE, 0xF8), contour=BORDURE)
    texte(diapo, 0.72, 6.22, 3.2, 0.24, "NOTES DE TOURNAGE", 10.5, BLEU, True)
    texte(diapo, 0.72, 6.5, 11.85, 0.4, plan["notes"], 12.5, TEXTE_DOUX)

    contenu_notes = (
        "NARRATION — "
        + plan["voix"]
        + "\n\nSCRIPT COMPLET DU CHAPITRE — "
        + plan["script"]
        + "\n\nTOURNAGE — "
        + plan["notes"]
    )
    notes(diapo, contenu_notes)


def diapositive_checklist(presentation):
    diapo = diapo_vide(presentation)
    fond_clair(diapo)
    en_tete(diapo, "Checklist avant tournage", "À valider avant l’enregistrement", "27")
    elements = [
        "Dernière version du web déployée sur l’URL montrée",
        "Cache du navigateur vidé ou fenêtre privée",
        "Navigateur réglé à 100 % et plein écran",
        "Données de démonstration actives",
        "Notifications système et gestionnaire de mots de passe coupés",
        "Aucun identifiant, mot de passe ou secret affiché",
        "Musique de fond libre de droits prévue",
        "Sous-titres français prévus si diffusion large",
    ]
    for index, element in enumerate(elements):
        colonne = 0 if index < 4 else 1
        ligne = index if index < 4 else index - 4
        x = 0.55 + colonne * 6.35
        y = 1.5 + ligne * 1.28
        rectangle(diapo, x, y, 5.95, 1.02, CARTE, contour=BORDURE)
        rectangle(diapo, x + 0.18, y + 0.29, 0.44, 0.44, VERT, arrondi=True)
        texte(diapo, x + 0.25, y + 0.34, 0.3, 0.28, "✓", 14, BLANC, True, PP_ALIGN.CENTER)
        texte(
            diapo, x + 0.82, y + 0.2, 4.9, 0.65,
            element, 14, TEXTE, ancrage=MSO_ANCHOR.MIDDLE,
        )
    notes(diapo, "Avant de lancer l’enregistrement, valider chaque point de cette checklist.")


def diapositive_montage(presentation):
    diapo = diapo_vide(presentation)
    fond_clair(diapo)
    en_tete(diapo, "Conseils de montage", "Rythme, lisibilité et cohérence visuelle", "28")
    conseils = [
        ("Rythme", "60 % interface · 25 % plans rapprochés · 15 % texte à l’écran.", TEAL),
        ("Durée des plans", "Garder chaque action visible au moins 2 secondes avant de couper.", BLEU),
        ("Zoom", "Zoom numérique léger 110–120 % sur un bouton, puis retour à 100 %.", AMBRE),
        ("Titres", "Incruster : Pilotage, Emploi du temps, Séances, Enseignants, Évaluations, Résultats, Heures.", BLEU_CLAIR),
        ("Final", "Terminer sur l’URL en gros caractères pendant 4 secondes.", VERT),
    ]
    for index, (titre, contenu, couleur) in enumerate(conseils):
        y = 1.45 + index * 1.1
        rectangle(diapo, 0.55, y, 12.2, 0.92, CARTE, contour=BORDURE)
        rectangle(diapo, 0.55, y, 0.08, 0.92, couleur, arrondi=False)
        texte(diapo, 0.82, y + 0.16, 2.2, 0.55, titre, 15, couleur, True, ancrage=MSO_ANCHOR.MIDDLE)
        texte(diapo, 3.15, y + 0.13, 9.25, 0.65, contenu, 14, TEXTE, ancrage=MSO_ANCHOR.MIDDLE)
    notes(diapo, "Appliquer ces règles de montage pour garder une vidéo fluide et lisible.")


def diapositive_finale(presentation):
    diapo = diapo_vide(presentation)
    rectangle(diapo, 0, 0, 13.333, 7.5, BLEU_NUIT, arrondi=False)
    rectangle(diapo, 0, 0, 0.18, 7.5, TEAL, arrondi=False)
    texte(diapo, 0.9, 1.45, 11.3, 0.9, "Prêt à tourner ?", 46, BLANC, True)
    texte(
        diapo, 0.92, 2.55, 11.2, 0.6,
        "La narration complète se trouve dans les notes de chaque diapositive.",
        19, RGBColor(0xDB, 0xE7, 0xFF),
    )
    rectangle(diapo, 0.9, 3.55, 8.5, 0.65, BLEU, arrondi=True)
    texte(
        diapo, 1.1, 3.71, 8.1, 0.35,
        "ciar-mali.onrender.com/app/", 20, BLANC, True, PP_ALIGN.CENTER,
    )
    texte(diapo, 0.9, 5.6, 11.2, 0.45, "CIAR-Mali — Script et storyboard vidéo", 14, TEAL, True)
    notes(diapo, "Merci. Lancer le tournage en suivant le storyboard et la checklist.")


def principal():
    chapitres, plans = lire_source()
    if not plans:
        raise SystemExit("Aucun plan trouvé dans le fichier source.")

    presentation = Presentation()
    presentation.slide_width = LARGEUR
    presentation.slide_height = HAUTEUR
    presentation.core_properties.title = "CIAR-Mali — Storyboard vidéo"
    presentation.core_properties.subject = "Script et storyboard de la présentation vidéo"
    presentation.core_properties.author = "CIAR-Mali"

    diapositive_titre(presentation)
    diapositive_mode_emploi(presentation)
    diapositive_vue_ensemble(presentation, chapitres)
    total = 3 + len(plans) + 3
    for index, plan in enumerate(plans):
        diapositive_plan(presentation, plan, index + 4, total)
    diapositive_checklist(presentation)
    diapositive_montage(presentation)
    diapositive_finale(presentation)

    presentation.save(SORTIE)
    print(f"Diaporama généré : {SORTIE} ({len(presentation.slides._sldIdLst)} diapositives)")


if __name__ == "__main__":
    principal()
