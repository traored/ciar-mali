"""Règles partagées sur les séances prises en compte dans les calculs.

Les séances de type « Devoir » ou « Examen » restent visibles dans le planning
et les écrans de saisie : elles sont simplement exclues des indicateurs
(séances planifiées, heures prévues/effectuées, taux d'exécution).
"""

TYPES_SEANCE_EVALUATION = frozenset({"DEVOIR", "EXAMEN"})


def est_seance_evaluation(type_seance: str | None) -> bool:
    """Vrai pour un type de séance « Devoir » ou « Examen »."""
    return (type_seance or "").strip().upper() in TYPES_SEANCE_EVALUATION


def filtrer_seances_comptables(seances):
    """Renvoie les séances à comptabiliser dans les calculs d'heures/taux.

    Le filtrage est fait en Python (et non en SQL) pour rester compatible avec
    SQLite comme avec PostgreSQL, et pour pouvoir réutiliser une source de
    données déjà chargée.
    """
    return [
        seance
        for seance in seances
        if not est_seance_evaluation(getattr(seance, "type_seance", None))
    ]
