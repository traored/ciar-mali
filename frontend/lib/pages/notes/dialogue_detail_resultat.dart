import 'package:flutter/material.dart';

import '../../theme.dart';
import '../../widgets/ui.dart';
import 'commun.dart';

/// Dialogue de détail d'un résultat (UE/ECUE), même rendu que l'espace Résultats.
class DialogueDetailResultat extends StatelessWidget {
  final Map<String, dynamic> donnees;
  final bool compensation;
  final bool compensationInterUe;
  final bool ponderation;

  const DialogueDetailResultat({
    super.key,
    required this.donnees,
    required this.compensation,
    required this.compensationInterUe,
    required this.ponderation,
  });

  @override
  Widget build(BuildContext context) {
    final resultat = donnees['resultat'] as Map<String, dynamic>? ?? {};
    final ues = (resultat['ues'] as List?) ?? [];
    return AlertDialog(
      title: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            '${donnees['etudiant'] ?? 'Étudiant'}',
            style: const TextStyle(fontSize: 19, fontWeight: FontWeight.w800),
          ),
          const SizedBox(height: 3),
          Text(
            '${donnees['matricule'] ?? ''} — ${donnees['niveau'] ?? ''} — Session ${resultat['session'] ?? 1}',
            style: const TextStyle(fontSize: 12, color: AppCouleurs.texteDoux),
          ),
        ],
      ),
      content: SizedBox(
        width: 760,
        child: ConstrainedBox(
          constraints: BoxConstraints(
            maxHeight: MediaQuery.sizeOf(context).height * 0.65,
          ),
          child: SingleChildScrollView(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Wrap(
                  spacing: 10,
                  runSpacing: 8,
                  children: [
                    Pastille(
                      'Moyenne ${noteTexte(resultat['moyenne'])}',
                      couleur: AppCouleurs.bleu,
                    ),
                    Pastille(
                      'Crédits ${resultat['credits_obtenus'] ?? 0}/${resultat['credits_total'] ?? 0}',
                      couleur: AppCouleurs.teal,
                    ),
                    Pastille(
                      '${resultat['mention'] ?? '—'}',
                      couleur: AppCouleurs.violet,
                    ),
                    Pastille(
                      '${resultat['decision'] ?? resultat['statut'] ?? '—'}',
                      couleur: couleurStatut(
                        '${resultat['decision'] ?? resultat['statut'] ?? ''}',
                      ),
                    ),
                    if (compensation)
                      const Pastille(
                        'Compensation ECUE activée',
                        couleur: AppCouleurs.teal,
                      ),
                    Pastille(
                      compensationInterUe
                          ? 'Compensation inter UE activée'
                          : 'Compensation inter UE désactivée',
                      couleur: compensationInterUe
                          ? AppCouleurs.vert
                          : AppCouleurs.ambre,
                    ),
                    Pastille(
                      ponderation
                          ? 'Moyenne UE pondérée par les ECUE'
                          : 'Moyenne UE sans coefficient ECUE',
                      couleur: AppCouleurs.violet,
                    ),
                  ],
                ),
                const SizedBox(height: 16),
                for (final ue in ues) _blocUE(ue as Map<String, dynamic>),
              ],
            ),
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Fermer'),
        ),
      ],
    );
  }

  Widget _blocUE(Map<String, dynamic> ue) {
    final ecues = (ue['ecues'] as List?) ?? [];
    final statut = '${ue['statut'] ?? ''}';
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: AppCouleurs.fond,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: AppCouleurs.bordure),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  '${ue['code']} — ${ue['nom']}',
                  style: const TextStyle(
                    fontWeight: FontWeight.w700,
                    fontSize: 13,
                  ),
                ),
              ),
              Pastille('${ue['credits']} crédits'),
              const SizedBox(width: 6),
              Pastille(
                'Moy. ${noteTexte(ue['moyenne'])}',
                couleur: AppCouleurs.bleu,
              ),
              const SizedBox(width: 6),
              Pastille(
                statut.isEmpty ? '—' : statut,
                couleur: couleurStatut(statut),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Table(
            columnWidths: {
              0: const FlexColumnWidth(1.0),
              1: const FlexColumnWidth(3.0),
              2: const FlexColumnWidth(0.8),
              3: const FlexColumnWidth(0.8),
              4: const FlexColumnWidth(0.8),
              5: const FlexColumnWidth(0.9),
              if (!compensation) 6: const FlexColumnWidth(1.0),
            },
            children: [
              TableRow(
                children: [
                  const _EnteteCellule('ECUE'),
                  const _EnteteCellule('Intitulé'),
                  const _EnteteCellule('Crédits'),
                  const _EnteteCellule('CC'),
                  const _EnteteCellule('Examen'),
                  const _EnteteCellule('Moyenne'),
                  if (!compensation) const _EnteteCellule('Statut'),
                ],
              ),
              for (final ecue in ecues)
                TableRow(
                  children: [
                    _Cellule('${ecue['code'] ?? ''}'),
                    _Cellule('${ecue['nom'] ?? ''}'),
                    _Cellule('${ecue['credits'] ?? '—'}'),
                    _Cellule(noteTexte(ecue['cc'])),
                    _Cellule(noteTexte(ecue['examen'])),
                    _Cellule(noteTexte(ecue['moyenne'])),
                    if (!compensation)
                      _Cellule(
                        (ecue['moyenne_jury'] ?? ecue['moyenne']) == null
                            ? '—'
                            : (((ecue['moyenne_jury'] ?? ecue['moyenne'])
                                          as num) >=
                                      10
                                  ? 'Validé'
                                  : 'Non validé'),
                      ),
                  ],
                ),
            ],
          ),
        ],
      ),
    );
  }
}

class _EnteteCellule extends StatelessWidget {
  final String texte;

  const _EnteteCellule(this.texte);

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Text(
        texte,
        style: const TextStyle(
          fontSize: 11,
          fontWeight: FontWeight.w700,
          color: AppCouleurs.texteDoux,
        ),
      ),
    );
  }
}

class _Cellule extends StatelessWidget {
  final String texte;

  const _Cellule(this.texte);

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 3),
      child: Text(texte, style: const TextStyle(fontSize: 12)),
    );
  }
}
