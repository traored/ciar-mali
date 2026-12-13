"""Génère une vidéo MP4 de 5 minutes avec voix off française.

Nécessite : imageio-ffmpeg (pip install imageio-ffmpeg) et une voix SAPI française.
Voix retenue : Microsoft Hortense Desktop (fr-FR).
Sortie : presentation-ciar-mali-5min.mp4 (à la racine du projet).
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import wave
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
SORTIE = (
    Path(sys.argv[1]).resolve()
    if len(sys.argv) > 1
    else BASE.parent / "presentation-ciar-mali-5min.mp4"
)
TEMP = Path("C:/Users/HP/AppData/Local/Temp/opencode/video_ciar_5min")
VOIX = "Microsoft Hortense Desktop"
W, H = 1280, 720

NAVY = (14, 27, 53)
BLEU = (30, 58, 138)
BLEU_CLAIR = (59, 91, 219)
TEAL = (13, 148, 136)
AMBRE = (217, 119, 6)
VERT = (22, 163, 74)
FOND = (244, 246, 251)
CARTE = (255, 255, 255)
BORDURE = (226, 232, 240)
TEXTE = (15, 23, 42)
TEXTE_DOUX = (100, 116, 139)
BLANC = (255, 255, 255)
LEGER = (219, 231, 255)

FONTS = Path("C:/Windows/Fonts")
POLICE = FONTS / "segoeui.ttf"
POLICE_GRAS = FONTS / "segoeuib.ttf"

DIAPOSITIVES = [
    {
        "especial": "titre",
        "titre": "CIAR-Mali",
        "sous": "Présentation de l’application en 5 minutes",
        "voix": (
            "Bienvenue dans CIAR-Mali. En cinq minutes, nous allons découvrir comment cette "
            "application simplifie la gestion des emplois du temps universitaires : planification, "
            "séances, présences, évaluations, résultats et suivi des heures enseignantes, réunis "
            "dans un seul outil."
        ),
    },
    {
        "titre": "Le besoin",
        "sous": "Une information fiable, diffusée au bon intervenant",
        "puces": [
            "La circulation de l’information est aussi importante que l’information elle-même.",
            "Une seule application web, entièrement en français, accessible depuis un navigateur.",
            "Aucune installation côté utilisateur : administration, enseignants et étudiants se connectent simplement.",
            "Chaque acteur dispose d’une vue adaptée à son rôle.",
        ],
        "voix": (
            "Dans une université, la circulation de l’information est aussi importante que "
            "l’information elle-même. Un emploi du temps mal diffusé, une séance non tracée ou un "
            "relevé d’heures retardé créent rapidement des incompréhensions. CIAR-Mali répond à ce "
            "besoin avec une interface unique, entièrement en français, accessible depuis un "
            "navigateur, sans installation côté utilisateur. Chaque acteur y trouve sa place. "
            "La base de démonstration contient douze enseignants, huit groupes et quatre cent "
            "quinze séances : de quoi explorer immédiatement toutes les fonctionnalités."
        ),
    },
    {
        "titre": "Quatre usages, une seule application",
        "sous": "Des droits clairs, définis par le rôle",
        "puces": [
            "Administrateur et gestionnaire : référentiels, génération et exports.",
            "Enseignant : mes cours, séances, présences, notes et suivi de cours.",
            "Étudiant : emploi du temps, notes, résultats et documents.",
            "Chacun voit uniquement ce qui le concerne.",
        ],
        "voix": (
            "L’administrateur et le gestionnaire pilotent les référentiels, génèrent les emplois du "
            "temps et produisent les exports. L’enseignant travaille dans son espace : mes cours, "
            "séances, feuilles de présence, saisie des notes et suivi de cours. L’étudiant consulte "
            "son emploi du temps, ses notes et ses documents. Les droits sont définis par le rôle, "
            "pour que chacun voie uniquement ce qui le concerne. Les rôles lecteur et superviseur "
            "complètent le dispositif pour la consultation et l’organisation des surveillances "
            "d’évaluations."
        ),
    },
    {
        "titre": "Pilotage administratif",
        "sous": "Génération automatique et contrôle des conflits",
        "puces": [
            "Tableau de bord : indicateurs, taux de réalisation et alertes.",
            "Référentiels : départements, filières, niveaux, groupes, salles, semestres, UE et ECUE.",
            "CM communs mutualisés, puis TD et TP répartis sans conflit.",
            "Les séances verrouillées sont préservées lors d’une nouvelle génération.",
        ],
        "voix": (
            "Le tableau de bord donne une lecture immédiate de l’activité : effectifs, séances "
            "planifiées, taux de réalisation et alertes. Les référentiels — départements, filières, "
            "niveaux, groupes, enseignants, salles, créneaux, semestres, UE et ECUE — sont gérés "
            "directement depuis l’interface. La génération automatique place les CM communs une "
            "seule fois pour tous les groupes d’un même niveau, puis répartit les TD et les TP en "
            "évitant les conflits d’enseignant, de salle et de groupe. Les séances verrouillées ne "
            "sont jamais écrasées. L’import Excel permet aussi de charger rapidement les données, "
            "tandis que les exports PDF et CSV sont générés côté serveur."
        ),
    },
    {
        "titre": "Emploi du temps",
        "sous": "La vue centrale, partagée par tous les acteurs",
        "puces": [
            "Filtres par niveau, groupe, salle ou enseignant.",
            "Chaque semaine est datée, par exemple du 12 au 17 octobre.",
            "L’étudiant voit son groupe par défaut et peut consulter les autres groupes du même niveau.",
            "Export PDF en un clic, avec la signature du responsable.",
        ],
        "voix": (
            "L’emploi du temps est la vue centrale. On peut filtrer par niveau, par groupe, par "
            "salle ou par enseignant, et chaque semaine est datée, par exemple du douze au "
            "dix-sept octobre. L’étudiant arrive directement sur l’emploi du temps de son niveau et "
            "de son groupe, tout en pouvant consulter les autres groupes du même niveau. Un clic "
            "suffit pour exporter le tout en PDF, avec la signature du responsable. Un créneau vide "
            "peut recevoir une séance en un clic, et les séances régulières se répètent sur "
            "plusieurs semaines tout en restant indépendantes."
        ),
    },
    {
        "titre": "Séances et suivi de cours",
        "sous": "De la planification à la traçabilité pédagogique",
        "puces": [
            "Semaine courante, recherche instantanée et compteur de résultats.",
            "Annulation hebdomadaire, rétablissement, statut et verrouillage.",
            "Présences : feuille d’appel avec commentaires.",
            "Suivi cours : intitulé du chapitre et grandes lignes enseignées.",
        ],
        "voix": (
            "L’espace Séances permet de travailler au niveau de chaque cours. La semaine courante "
            "est proposée par défaut, les semaines sont adaptées au semestre, la recherche trouve "
            "rapidement une séance et un compteur affiche le nombre de résultats. Une séance peut "
            "être annulée pour une semaine seulement, rétablie, marquée effectuée ou verrouillée. "
            "En ouvrant son détail, deux boutons apparaissent côte à côte : Présences, pour la "
            "feuille d’appel, et Suivi cours. Ce dernier enregistre l’intitulé du chapitre et les "
            "grandes lignes enseignées. La recherche, le compteur, la scrollbar et le bouton de "
            "réinitialisation rendent la navigation confortable, même sur une longue liste."
        ),
    },
    {
        "titre": "Espace enseignant",
        "sous": "Un quotidien simplifié, dans l’année courante",
        "puces": [
            "Mes cours : semestre adapté à l’année courante et filtre Groupe.",
            "Feuille de présence avec commentaire facultatif.",
            "Saisie des notes limitée à l’année courante, côté serveur et dans l’interface.",
            "Évaluations : filtre Semestre et ECUE avec l’année universitaire.",
        ],
        "voix": (
            "Côté enseignant, l’espace Mes cours s’adapte automatiquement au semestre de l’année "
            "courante et propose un sélecteur de groupe. La feuille de présence permet de cocher "
            "les étudiants présents et d’ajouter un commentaire. La saisie des notes est limitée à "
            "l’année courante, côté serveur comme dans l’interface. Les évaluations ajoutent un "
            "filtre Semestre en plus du filtre Niveau, et les options d’ECUE affichent l’année "
            "universitaire pour éviter les confusions. Les enseignants ne peuvent ainsi modifier "
            "que les évaluations de l’année en cours, ce qui sécurise les bulletins et les "
            "délibérations."
        ),
    },
    {
        "titre": "Résultats et documents",
        "sous": "Des données cohérentes, des documents prêts à l’emploi",
        "puces": [
            "Niveau, semestre et année cohérents dans les résultats.",
            "Les étudiants passés au niveau supérieur ne sont pas inclus à tort.",
            "Relevés de notes, procès-verbaux, attestations et relevés de passage.",
            "Documents générés côté serveur et téléchargés directement.",
        ],
        "voix": (
            "Dans Résultats, le choix d’un niveau et d’un semestre d’une année donnée affiche "
            "uniquement les étudiants réellement inscrits à ce niveau pour cette année. Les "
            "étudiants passés au niveau supérieur ne sont pas inclus à tort. Les relevés de notes, "
            "procès-verbaux de délibération, attestations et relevés de passage sont générés côté "
            "serveur, puis téléchargés directement depuis l’interface."
        ),
    },
    {
        "titre": "Relevés mensuels des heures",
        "sous": "Suivi de charge pour l’enseignant et l’administration",
        "puces": [
            "Choix d’un mois et d’une année.",
            "Heures totales, effectuées et restantes, avec détail par ECUE.",
            "Liste des enseignants : matricule, prénom, nom et bouton Voir détail.",
            "Export XLSX de toutes les charges mensuelles.",
        ],
        "voix": (
            "Le nouvel espace Relevés mensuels des heures répond au besoin de suivi de charge. "
            "L’enseignant choisit un mois et une année : il voit ses heures totales, ses heures "
            "effectuées et ses heures restantes, avec le détail par ECUE. L’administrateur ou le "
            "gestionnaire voit la liste de tous les enseignants, avec matricule, prénom et nom, un "
            "bouton Voir détail par ligne, et un export XLSX de toutes les charges mensuelles. "
            "Le calcul s’appuie sur la date réelle de chaque séance, et les séances annulées sont "
            "exclues du total."
        ),
    },
    {
        "especial": "final",
        "titre": "Merci",
        "sous": "CIAR-Mali — Gestion des emplois du temps universitaires",
        "voix": (
            "CIAR-Mali est donc bien plus qu’un simple emploi du temps : c’est un espace de "
            "coordination entre l’administration, les enseignants et les étudiants. L’application "
            "est en ligne à l’adresse ciar-mali point onrender point com, slash app. L’interface "
            "est servie par FastAPI et Flutter Web, avec une base SQLite pour la découverte et "
            "PostgreSQL en production. Merci de votre attention."
        ),
    },
]


def police(taille: int, gras: bool = False):
    return ImageFont.truetype(str(POLICE_GRAS if gras else POLICE), taille)


def envelopper(dessin: ImageDraw.ImageDraw, texte: str, font, largeur: int) -> str:
    lignes: list[str] = []
    courante = ""
    for mot in texte.split():
        essai = f"{courante} {mot}".strip()
        if dessin.textlength(essai, font=font) <= largeur:
            courante = essai
        else:
            if courante:
                lignes.append(courante)
            courante = mot
    if courante:
        lignes.append(courante)
    return "\n".join(lignes)


def image_titre(dessin: ImageDraw.ImageDraw):
    dessin.rectangle([0, 0, W, H], fill=NAVY)
    dessin.rectangle([0, 0, 14, H], fill=TEAL)
    dessin.text((80, 95), "PRÉSENTATION VIDÉO · 5 MINUTES", font=police(18, True), fill=TEAL)
    dessin.text((74, 175), "CIAR-Mali", font=police(76, True), fill=BLANC)
    dessin.text((80, 285), "Gestion des emplois du temps universitaires", font=police(30), fill=LEGER)
    dessin.rounded_rectangle([80, 380, 470, 445], radius=18, fill=BLEU)
    dessin.text((105, 400), "Planification · Suivi · Résultats", font=police(19, True), fill=BLANC)
    dessin.rounded_rectangle([495, 380, 1000, 445], radius=18, fill=(22, 43, 79))
    dessin.text((520, 400), "Administration · Enseignants · Étudiants", font=police(18), fill=LEGER)
    dessin.text((80, 520), "ciar-mali.onrender.com/app/", font=police(24, True), fill=TEAL)
    dessin.text((80, 660), "Voix off : Microsoft Hortense Desktop (fr-FR)", font=police(14), fill=(147, 168, 200))


def image_finale(dessin: ImageDraw.ImageDraw):
    dessin.rectangle([0, 0, W, H], fill=NAVY)
    dessin.rectangle([0, 0, 14, H], fill=TEAL)
    dessin.text((80, 180), "Merci", font=police(74, True), fill=BLANC)
    dessin.text((82, 290), "CIAR-Mali — Gestion des emplois du temps universitaires", font=police(26), fill=LEGER)
    dessin.rounded_rectangle([80, 390, 830, 465], radius=18, fill=BLEU)
    dessin.text((105, 415), "ciar-mali.onrender.com/app/", font=police(25, True), fill=BLANC,)
    dessin.text((80, 660), "Script, storyboard et voix off générés localement", font=police(14), fill=(147, 168, 200))


def generer_image(index: int, donnees: dict, chemin: Path):
    image = Image.new("RGB", (W, H), FOND)
    dessin = ImageDraw.Draw(image)

    if donnees.get("especial") == "titre":
        image_titre(dessin)
    elif donnees.get("especial") == "final":
        image_finale(dessin)
    else:
        dessin.rectangle([0, 0, W, 92], fill=NAVY)
        dessin.rectangle([0, 92, W, 98], fill=TEAL)
        dessin.text((50, 18), donnees["titre"], font=police(34, True), fill=BLANC)
        dessin.text((52, 60), donnees["sous"], font=police(17), fill=LEGER)
        dessin.rounded_rectangle([W - 150, 22, W - 48, 72], radius=14, fill=TEAL)
        dessin.text(
            (W - 99, 47),
            f"{index:02d} / {len(DIAPOSITIVES):02d}",
            font=police(16, True),
            fill=BLANC,
            anchor="mm",
        )

        couleurs = [TEAL, BLEU, AMBRE, VERT]
        y = 135
        for numero, puce in enumerate(donnees["puces"]):
            hauteur = 112
            dessin.rounded_rectangle(
                [60, y, W - 60, y + hauteur], radius=16, fill=CARTE, outline=BORDURE, width=2
            )
            dessin.rectangle([60, y + 12, 69, y + hauteur - 12], fill=couleurs[numero % 4])
            dessin.ellipse(
                [92, y + 39, 116, y + 63], fill=couleurs[numero % 4]
            )
            dessin.text(
                (104, y + 51),
                str(numero + 1),
                font=police(13, True),
                fill=BLANC,
                anchor="mm",
            )
            font_texte = police(18)
            ligne = envelopper(dessin, puce, font_texte, W - 220)
            dessin.multiline_text(
                (140, y + 23), ligne, font=font_texte, fill=TEXTE, spacing=7
            )
            y += hauteur + 14

        dessin.rectangle([0, H - 46, W, H], fill=(232, 238, 248))
        dessin.text((60, H - 33), "ciar-mali.onrender.com/app/", font=police(15, True), fill=BLEU)

    image.save(chemin)


def synthetiser(texte: str, wav: Path, rate: int):
    txt = wav.with_suffix(".txt")
    txt.write_text(texte, encoding="utf-8")
    commande = f"""
Add-Type -AssemblyName System.Speech
$voix = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voix.SelectVoice('{VOIX}')
$voix.Rate = {rate}
$voix.SetOutputToWaveFile('{wav.as_posix()}')
$voix.Speak((Get-Content -Path '{txt.as_posix()}' -Raw -Encoding UTF8))
$voix.Dispose()
"""
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", commande],
        check=True,
        capture_output=True,
        text=True,
    )


def duree_wav(chemin: Path) -> float:
    with wave.open(str(chemin), "rb") as fichier:
        return fichier.getnframes() / fichier.getframerate()


def concatener_wav(fichiers: list[Path], sortie: Path):
    parametres = None
    fragments = []
    for fichier in fichiers:
        with wave.open(str(fichier), "rb") as fichier_wav:
            if parametres is None:
                parametres = fichier_wav.getparams()
            fragments.append(fichier_wav.readframes(fichier_wav.getnframes()))
    with wave.open(str(sortie), "wb") as fichier_wav:
        fichier_wav.setnchannels(parametres.nchannels)
        fichier_wav.setsampwidth(parametres.sampwidth)
        fichier_wav.setframerate(parametres.framerate)
        fichier_wav.writeframes(b"".join(fragments))


def principale():
    TEMP.mkdir(parents=True, exist_ok=True)
    dossier_images = TEMP / "images"
    dossier_images.mkdir(exist_ok=True)

    mots = sum(len(d["voix"].split()) for d in DIAPOSITIVES)
    print(f"Texte : {mots} mots · voix {VOIX}")

    meilleur = None
    for rate in (2, 3, 1, 4):
        dossier_audio = TEMP / f"audio_rate_{rate}"
        dossier_audio.mkdir(exist_ok=True)
        fichiers = []
        for index, diapo in enumerate(DIAPOSITIVES, start=1):
            wav = dossier_audio / f"voix_{index:02d}.wav"
            synthetiser(diapo["voix"], wav, rate)
            fichiers.append(wav)
        durees = [duree_wav(f) for f in fichiers]
        total = sum(durees)
        ecart = abs(total - 300)
        print(f"  taux {rate:+d} : {total:.1f} s ({total/60:.2f} min)")
        if meilleur is None or ecart < meilleur[0]:
            meilleur = (ecart, rate, dossier_audio, fichiers, durees)
        if ecart <= 8:
            break

    ecart, rate, dossier_audio, fichiers, durees = meilleur
    print(f"Taux retenu : {rate:+d} · durée voix : {sum(durees):.1f} s")

    audio_final = TEMP / "narration.wav"
    concatener_wav(fichiers, audio_final)

    images = []
    for index, diapo in enumerate(DIAPOSITIVES, start=1):
        image = dossier_images / f"diapo_{index:02d}.png"
        generer_image(index, diapo, image)
        images.append(image)

    liste = TEMP / "liste.txt"
    with liste.open("w", encoding="utf-8") as fichier:
        for image, duree in zip(images, durees):
            fichier.write(f"file '{image.as_posix()}'\n")
            fichier.write(f"duration {duree:.3f}\n")
        fichier.write(f"file '{images[-1].as_posix()}'\n")

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    commande = [
        ffmpeg,
        "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", liste.as_posix(),
        "-i", audio_final.as_posix(),
        "-vf", "fps=30",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        "-shortest",
        str(SORTIE),
    ]
    subprocess.run(commande, check=True, capture_output=True, text=True)
    print(f"Vidéo générée : {SORTIE} · {sum(durees):.1f} s")


if __name__ == "__main__":
    principale()
