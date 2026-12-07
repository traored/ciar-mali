# CIAR-Mali — Script et storyboard de la présentation vidéo

**Durée cible :** 9 min 20 (format 8–10 min)  
**Format :** 16:9, 1920×1080, voix off en français  
**Public :** administrateurs, gestionnaires, enseignants, étudiants et grand public  
**URL à montrer :** `https://ciar-mali.onrender.com/app/`  
**Ton :** clair, institutionnel, dynamique sans être commercial.

> Règle de tournage : ne jamais afficher d’identifiant ni de mot de passe. Se connecter avec un compte de démonstration fourni séparément, puis masquer les champs de connexion dès que possible.

---

## 1. Script narré complet

### [0:00 – 0:35] Ouverture

CIAR-Mali est une application web de gestion des emplois du temps universitaires. Elle réunit, dans un seul outil, la planification des cours, le suivi des séances, les présences, les évaluations, les résultats et le suivi des heures enseignantes. Cette présentation montre comment l’application sert concrètement l’administration, les enseignants et les étudiants.

### [0:35 – 1:15] Le besoin

Dans une université, la circulation de l’information est aussi importante que l’information elle-même. Un emploi du temps mal diffusé, une séance non tracée ou un relevé d’heures retardé créent des incompréhensions pour tout le monde. CIAR-Mali répond à ce besoin avec une interface unique, en français, accessible depuis un navigateur, sans installation côté utilisateur.

### [1:15 – 2:10] Connexion et rôles

La connexion ne préremplit aucun identifiant : chacun saisit les siens. L’application reconnaît ensuite le rôle de l’utilisateur. L’administrateur et le gestionnaire pilotent les référentiels et la génération. L’enseignant travaille dans son espace : mes cours, séances, présences, notes et suivi de cours. L’étudiant consulte son emploi du temps, ses notes et ses documents. D’autres rôles, comme lecteur ou superviseur, peuvent consulter ou organiser les surveillances selon les droits définis.

### [2:10 – 3:20] Pilotage administratif

Le tableau de bord donne une lecture immédiate de l’activité : effectifs, séances planifiées, taux de réalisation et alertes. Les référentiels — départements, filières, niveaux, groupes, enseignants, salles, créneaux, semestres, UE et ECUE — sont gérés depuis l’interface. La génération automatique place les CM communs une seule fois par niveau, puis répartit les TD et les TP en évitant les conflits d’enseignant, de salle et de groupe. Les séances verrouillées sont préservées lors d’une nouvelle génération. Les exports PDF fournissent des emplois du temps globaux, par niveau, par groupe ou par salle, avec la période de chaque semaine et la signature du responsable.

### [3:20 – 4:20] L’emploi du temps

L’emploi du temps est le point d’entrée visuel. L’administrateur peut afficher une vue globale, filtrer par niveau ou par groupe, et exporter le résultat. L’enseignant voit ses propres séances et retrouve automatiquement le semestre adapté à l’année courante. L’étudiant, lui, arrive directement sur l’emploi du temps de son niveau et de son groupe, tout en pouvant consulter les autres groupes du même niveau. Le code et l’intitulé de l’ECUE sont affichés, par exemple « Algèbre », et chaque semaine est datée, par exemple « Semaine 1, du 12 au 17 octobre 2026 ».

### [4:20 – 5:30] Les séances

L’espace Séances permet de travailler au niveau de chaque cours. La semaine courante est proposée par défaut, les semaines disponibles sont adaptées au semestre, et la recherche trouve rapidement une séance par enseignant, ECUE, salle ou groupe. Un compteur indique le nombre de résultats, et le tableau conserve une scrollbar verticale pour les longues listes. Une séance peut être créée manuellement, annulée pour une semaine seulement, rétablie, marquée comme effectuée ou verrouillée. La création rapide depuis un créneau vide de la grille préremplit le contexte. Les séances régulières répètent le même cours sur plusieurs semaines, tout en gardant chaque semaine indépendante.

### [5:30 – 6:30] Cliquer sur une séance : présences et suivi de cours

Lorsqu’on ouvre le détail d’une séance, deux actions sont disponibles côte à côte. « Présences » ouvre la feuille d’appel : l’enseignant coche les étudiants présents et peut ajouter un commentaire. « Suivi cours » est le nouvel espace de traçabilité pédagogique. Il contient deux parties : l’intitulé du chapitre enseigné et les contenus, c’est-à-dire les grandes lignes du cours. L’enseignant remplit ces champs, enregistre, et l’information est conservée sur la séance. Les administrateurs et gestionnaires peuvent également consulter ou compléter ce suivi.

### [6:30 – 7:20] Évaluations et saisie des notes

L’espace Évaluations ajoute un filtre par semestre en plus du filtre par niveau. Les options d’ECUE affichent l’année universitaire, ce qui évite les confusions entre deux années. Côté saisie, les enseignants ne peuvent saisir que les notes de l’année courante : le sélecteur de semestre est limité en conséquence et le serveur refuse toute tentative sur une autre année. Cette règle protège la cohérence du bulletin et des décisions de jury.

### [7:20 – 8:10] Résultats et documents

Dans Résultats, le choix d’un niveau et d’un semestre d’une année donnée affiche uniquement les étudiants réellement inscrits à ce niveau pour cette année. Les étudiants passés au niveau supérieur ne sont pas inclus à tort. Les documents — relevés de notes, procès-verbaux de délibération, attestations et relevés de passage — sont générés côté serveur et téléchargés directement depuis l’interface.

### [8:10 – 9:00] Relevés mensuels des heures

Le nouvel espace « Relevés mensuels des heures » répond à un besoin de suivi précis. L’enseignant choisit un mois et une année, puis voit ses heures totales, ses heures effectuées et ses heures restantes, avec le détail par ECUE. L’administrateur ou le gestionnaire voit la liste des enseignants avec matricule, prénom et nom, un bouton « Voir détail » devant chaque ligne, et un export XLSX de toutes les charges pour le mois choisi. Le calcul repose sur la date réelle des séances : début du semestre, semaine et jour du créneau. Les séances annulées sont exclues.

### [9:00 – 9:20] Conclusion

CIAR-Mali est donc bien plus qu’un emploi du temps : c’est un espace de coordination entre l’administration, les enseignants et les étudiants. L’application est mise en ligne à l’adresse `ciar-mali.onrender.com/app/`. Elle repose sur FastAPI, Flutter Web et une base qui peut aller de SQLite pour la découverte à PostgreSQL en production. Un seul objectif : rendre la vie universitaire plus lisible, jour après jour.

---

## 2. Storyboard de tournage

| Temps | Plan / écran | Action à l’écran | Texte ou élément visible | Voix off / intention | Notes de tournage |
|---|---|---|---|---|---|
| 0:00–0:08 | écran titre | Fondu sur le logo/nom du projet | **CIAR-Mali**<br>Gestion des emplois du temps universitaires | « CIAR-Mali est une application web… » | Plan fixe, musique douce. |
| 0:08–0:20 | montage rapide | 4 coupes : EDT, Séances, Notes, Relevés | Léger fondu avec les noms des modules | « Elle réunit… planification, suivi, présences, évaluations… » | 1 à 2 s par plan. |
| 0:20–0:35 | navigateur | Ouverture de `https://ciar-mali.onrender.com/app/` | Barre d’adresse visible, puis plein écran | « …accessibles depuis un navigateur, sans installation. » | Zoom navigateur à 100 %. |
| 0:35–0:55 | page de connexion | Curseur vers les champs, puis connexion | **Connexion** — aucun identifiant prérempli | « La connexion ne préremplit aucun identifiant… » | Ne pas filtrer les champs une fois remplis. |
| 0:55–1:15 | menu latéral | Dépliage du menu par rôle | **Mon espace / Pilotage / Gestion des notes** | « L’application reconnaît le rôle… » | Alterner rapidement les vues admin / enseignant / étudiant. |
| 1:15–1:40 | Tableau de bord admin | Survol des cartes d’indicateurs | Cartes : séances, enseignants, taux de réalisation | « Le tableau de bord donne une lecture immédiate… » | Ralentir le curseur sur 2 indicateurs. |
| 1:40–2:10 | Génération + conflits | Clic sur générer, affichage du résultat | **Génération terminée**, conflits éventuels | « Les CM communs sont placés une fois… conflits évités… » | Utiliser la base de démo. |
| 2:10–2:40 | Référentiels | Parcours départements → filières → groupes | Listes propres, boutons d’action | « Les référentiels sont gérés depuis l’interface… » | Ne pas ouvrir de formulaire sensible. |
| 2:40–3:20 | Export PDF | Téléchargement d’un EDT | Nom de fichier PDF visible 1 s | « Les exports PDF rappellent la semaine et la signature… » | Grossir brièvement le nom du fichier. |
| 3:20–3:50 | EDT admin | Sélection niveau puis groupe | **Semaine 1 — du 12 au 17 octobre 2026** | « L’emploi du temps est le point d’entrée visuel… » | Mettre en évidence la période de semaine. |
| 3:50–4:20 | EDT étudiant | Connexion étudiant, affichage défaut, puis autre groupe même niveau | Pastille **Groupe courant**, puis **Autres groupes** | « L’étudiant arrive sur son groupe et peut voir les autres groupes du même niveau. » | Ne pas montrer le matricule complet si sensible. |
| 4:20–4:50 | Séances — filtres | Semaine courante, recherche, scrollbar | Compteur **« X séance(s) »** | « La semaine courante est proposée par défaut… » | Faire apparaître le compteur 2 s. |
| 4:50–5:30 | Séances — actions | Statut, annulation semaine, verrouillage | Tooltips **Changer le statut**, **Verrouiller** | « Chaque semaine reste indépendante… » | Cadrer la ligne sélectionnée. |
| 5:30–5:50 | Détail séance | Clic sur une séance dans l’EDT | Boutons **Présences** et **Suivi cours** | « En ouvrant une séance, deux actions sont disponibles… » | Plan rapproché sur les deux boutons. |
| 5:50–6:10 | Feuille de présence | Cases cochées, commentaire | **Feuille de présence** | « Présences ouvre la feuille d’appel… » | Cocher 3 étudiants seulement. |
| 6:10–6:30 | Dialogue Suivi cours | Saisir chapitre + contenus, enregistrer | **Intitulé chapitre** / **Contenus** | « Suivi cours conserve le chapitre et les grandes lignes… » | Message **« Suivi du cours enregistré. »** visible. |
| 6:30–7:00 | Évaluations | Filtre Niveau + Semestre, option ECUE avec année | **ECUE · 2026-2027** | « Le filtre Semestre complète le filtre Niveau… » | Surbrillance sur l’année dans l’option. |
| 7:00–7:20 | Saisie notes | Sélecteur semestre limité | **Année courante uniquement** | « Les enseignants ne saisissent que l’année courante… » | Ne pas saisir de note réelle. |
| 7:20–7:50 | Résultats | Choix niveau + semestre, tableau filtré | **Niveau / Semestre / Année** | « Seuls les étudiants inscrits au bon niveau et à la bonne année apparaissent. » | Montrer le filtre actif. |
| 7:50–8:10 | Documents | Téléchargement relevé + attestation | Noms de fichiers PDF/ZIP | « Les documents sont générés côté serveur… » | 1 s sur le fichier téléchargé. |
| 8:10–8:40 | Relevés — enseignant | Mois + année, cartes, Voir détail | **Totales / Effectuées / Restantes** | « L’enseignant voit ses heures du mois choisi… » | Garder le dialog ouvert 3 s. |
| 8:40–9:00 | Relevés — admin | Liste enseignants, icône œil, Exporter | **Matricule / Prénom / Nom / Exporter** | « L’administrateur voit la liste et exporte en XLSX… » | Montrer le fichier `.xlsx`. |
| 9:00–9:20 | Écran final | Logo, URL, remerciements | **ciar-mali.onrender.com/app/** | « Un seul objectif : rendre la vie universitaire plus lisible… » | Fondu out sur la musique. |

---

## 3. Checklist avant tournage

- [ ] S’assurer que le dernière version du web est déployée sur l’URL montrée.
- [ ] Vider le cache du navigateur ou utiliser une fenêtre privée.
- [ ] Régler le navigateur en **100 %** et le plein écran pour les séquences interface.
- [ ] Utiliser les données de démonstration : 12 enseignants, 8 groupes, 415 séances / 830 h.
- [ ] Couper les notifications système et les gestionnaires de mots de passe.
- [ ] Ne jamais filtrer ni écrire un mot de passe, une clé API ou une chaîne de connexion.
- [ ] Prévoir une musique de fond libre de droits et une voix off posée.
- [ ] Ajouter des sous-titres français si la vidéo est destinée à un large public.

## 4. Conseils de montage

- Alterner les plans : 60 % interface, 25 % plans rapprochés sur une action, 15 % texte à l’écran.
- Garder chaque action visible au moins 2 secondes avant de couper.
- Utiliser un zoom numérique léger (110–120 %) pour mettre en évidence un bouton, puis revenir à 100 %.
- Incruster les titres de chapitre : **Pilotage**, **Emploi du temps**, **Séances**, **Enseignants**, **Évaluations**, **Résultats**, **Heures**.
- Terminer par l’URL en gros caractères pendant 4 secondes.
