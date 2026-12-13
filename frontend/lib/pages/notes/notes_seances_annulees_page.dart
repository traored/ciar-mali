import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../state/app_state.dart';
import '../../theme.dart';
import '../../widgets/ui.dart';
import 'commun.dart';

/// Espace « Séances annulées ».
///
/// - Administrateur/Gestionnaire : liste des enseignants ayant au moins une
///   séance annulée, avec accès au détail.
/// - Enseignant : détail de ses propres séances annulées.
class NotesSeancesAnnuleesPage extends StatefulWidget {
  const NotesSeancesAnnuleesPage({super.key});

  @override
  State<NotesSeancesAnnuleesPage> createState() => _NotesSeancesAnnuleesPageState();
}

class _NotesSeancesAnnuleesPageState extends State<NotesSeancesAnnuleesPage> {
  int? _semestreId;
  bool _chargement = false;
  String? _erreur;
  List<Map<String, dynamic>> _lignes = [];
  Map<String, dynamic> _totaux = {};
  Map<String, dynamic>? _detailEnseignant;
  List<Map<String, dynamic>> _seancesDetail = [];
  bool _chargementDetail = false;
  final _recherche = TextEditingController();
  String _filtre = '';

  @override
  void dispose() {
    _recherche.dispose();
    super.dispose();
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final app = context.read<AppState>();
    if (_semestreId != app.semestreId) {
      _semestreId = app.semestreId;
      _charger();
    }
  }

  Future<void> _charger() async {
    final app = context.read<AppState>();
    setState(() {
      _chargement = true;
      _erreur = null;
    });
    try {
      final donnees = await app.api.get('/notes/seances-annulees', {
        if (_semestreId != null) 'semestre_id': _semestreId,
      }) as Map<String, dynamic>;
      if (!mounted) return;
      final lignes = ((donnees['lignes'] as List?) ?? [])
          .map((l) => Map<String, dynamic>.from(l as Map))
          .toList();
      setState(() {
        _lignes = lignes;
        _totaux = Map<String, dynamic>.from(donnees['totaux'] as Map? ?? {});
      });
      if (app.estEnseignant && !app.peutModifier) {
        final enseignantId = app.utilisateur?.enseignantId;
        if (enseignantId is int) {
          await _chargerDetail(enseignantId, afficherDialogue: false);
        } else if (lignes.isNotEmpty && lignes.first['enseignant_id'] is int) {
          await _chargerDetail(lignes.first['enseignant_id'] as int, afficherDialogue: false);
        }
      }
    } catch (e) {
      if (mounted) setState(() => _erreur = e.toString());
    } finally {
      if (mounted) setState(() => _chargement = false);
    }
  }

  Future<void> _chargerDetail(int enseignantId, {bool afficherDialogue = true}) async {
    final app = context.read<AppState>();
    if (afficherDialogue) {
      setState(() => _chargementDetail = true);
    }
    try {
      final detail = await app.api.get('/notes/seances-annulees/detail', {
        'enseignant_id': enseignantId,
        if (_semestreId != null) 'semestre_id': _semestreId,
      }) as Map<String, dynamic>;
      if (!mounted) return;
      final seances = ((detail['seances'] as List?) ?? [])
          .map((s) => Map<String, dynamic>.from(s as Map))
          .toList();
      setState(() {
        _detailEnseignant = Map<String, dynamic>.from(detail['enseignant'] as Map? ?? {});
        _seancesDetail = seances;
      });
      if (afficherDialogue) {
        await showDialog<void>(
          context: context,
          builder: (context) => _DialogueDetailSeancesAnnulees(
            enseignant: _detailEnseignant ?? {},
            seances: seances,
          ),
        );
      }
    } catch (e) {
      if (mounted) afficherMessage(context, e.toString(), erreur: true);
    } finally {
      if (mounted && afficherDialogue) setState(() => _chargementDetail = false);
    }
  }

  List<Map<String, dynamic>> get _lignesFiltrees {
    final cible = _filtre.trim().toLowerCase();
    if (cible.isEmpty) return _lignes;
    return _lignes.where((l) {
      final texte = '${l['matricule'] ?? ''} ${l['prenom'] ?? ''} ${l['nom'] ?? ''} ${l['nom_complet'] ?? ''}'.toLowerCase();
      return texte.contains(cible);
    }).toList();
  }

  @override
  Widget build(BuildContext context) {
    final app = context.watch<AppState>();
    final estPersonnelAdmin = app.peutModifier;
    final estEnseignantSimple = app.estEnseignant && !estPersonnelAdmin;

    return SingleChildScrollView(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          EntetePage(
            titre: 'Séances annulées',
            sousTitre: estEnseignantSimple
                ? 'Vos séances annulées, séance par séance.'
                : 'Enseignants ayant au moins une séance annulée.',
            actions: [
              OutlinedButton.icon(
                onPressed: _chargement ? null : _charger,
                icon: const Icon(Icons.refresh, size: 18),
                label: const Text('Actualiser'),
              ),
            ],
          ),
          const SizedBox(height: 20),
          CarteSection(
            child: Wrap(
              spacing: 18,
              runSpacing: 14,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                selecteurSemestre(
                  app,
                  _semestreId,
                  (valeur) => app.selectionnerSemestre(valeur),
                ),
                if (estEnseignantSimple)
                  Pastille(
                    '${_totaux['annulees'] ?? 0} séance(s) annulée(s)',
                    couleur: AppCouleurs.rouge,
                  ),
              ],
            ),
          ),
          if (_erreur != null) ...[
            const SizedBox(height: 14),
            Text(_erreur!, style: const TextStyle(color: AppCouleurs.rouge)),
          ],
          const SizedBox(height: 16),
          if (_chargement)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 60),
              child: Center(child: CircularProgressIndicator()),
            )
          else ...[
            _cartes(estEnseignantSimple),
            const SizedBox(height: 16),
            if (estEnseignantSimple) _vueEnseignant() else _vueListe(),
          ],
        ],
      ),
    );
  }

  Widget _cartes(bool estEnseignantSimple) {
    final cartes = [
      CarteIndicateur(
        libelle: estEnseignantSimple ? 'Séances effectuées' : 'Enseignants',
        valeur: '${estEnseignantSimple ? (_totaux['effectuees'] ?? 0) : (_totaux['enseignants'] ?? 0)}',
        icone: estEnseignantSimple ? Icons.check_circle_outline : Icons.people_outline,
        couleur: AppCouleurs.bleu,
        detail: estEnseignantSimple ? null : '${_totaux['enseignants'] ?? 0} concerné(s)',
      ),
      CarteIndicateur(
        libelle: 'Séances effectuées',
        valeur: '${_totaux['effectuees'] ?? 0}',
        icone: Icons.event_available_outlined,
        couleur: AppCouleurs.vert,
      ),
      CarteIndicateur(
        libelle: 'Séances annulées',
        valeur: '${_totaux['annulees'] ?? 0}',
        icone: Icons.event_busy_outlined,
        couleur: AppCouleurs.rouge,
      ),
      CarteIndicateur(
        libelle: "Taux d'annulation",
        valeur: '${noteTexte(_totaux['taux'], decimales: 1)} %',
        icone: Icons.insights_outlined,
        couleur: AppCouleurs.ambre,
      ),
    ];
    return LayoutBuilder(
      builder: (context, contraintes) {
        if (contraintes.maxWidth < 900) {
          return Wrap(
            spacing: 14,
            runSpacing: 14,
            children: [
              for (final carte in cartes)
                SizedBox(width: (contraintes.maxWidth - 14) / 2, child: carte),
            ],
          );
        }
        return Row(
          children: [
            for (var i = 0; i < cartes.length; i++) ...[
              if (i > 0) const SizedBox(width: 14),
              Expanded(child: cartes[i]),
            ],
          ],
        );
      },
    );
  }

  Widget _vueEnseignant() {
    if (_chargementDetail) {
      return const Padding(
        padding: EdgeInsets.symmetric(vertical: 30),
        child: Center(child: CircularProgressIndicator()),
      );
    }
    if (_seancesDetail.isEmpty) {
      return const CarteTableau(
        child: EtatVide(
          message: 'Aucune séance annulée pour ce semestre.',
          icone: Icons.event_available_outlined,
        ),
      );
    }
    final nom = '${_detailEnseignant?['nom_complet'] ?? ''}';
    return CarteSection(
      titre: nom.isEmpty ? 'Mes séances annulées' : nom,
      sousTitre: '${_seancesDetail.length} séance(s) annulée(s)',
      child: Column(
        children: [
          for (final s in _seancesDetail) _tuileSeance(s),
        ],
      ),
    );
  }

  Widget _vueListe() {
    final lignes = _lignesFiltrees;
    return CarteTableau(
      child: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(18),
            child: Row(
              children: [
                ChampRecherche(
                  controleur: _recherche,
                  hint: 'Rechercher un enseignant…',
                  onChanged: (valeur) => setState(() => _filtre = valeur),
                ),
                const Spacer(),
                Pastille('${lignes.length} enseignant(s)'),
              ],
            ),
          ),
          const Divider(height: 1),
          if (lignes.isEmpty)
            const EtatVide(
              message: 'Aucun enseignant avec séance annulée pour ce filtre.',
              icone: Icons.search_off_outlined,
            )
          else
            Scrollbar(
              scrollbarOrientation: ScrollbarOrientation.bottom,
              child: SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: DataTable(
                  columnSpacing: 20,
                  horizontalMargin: 18,
                  showCheckboxColumn: false,
                  columns: const [
                    DataColumn(label: Text('MATRICULE')),
                    DataColumn(label: Text('PRÉNOM')),
                    DataColumn(label: Text('NOM')),
                    DataColumn(label: Text('SÉANCES EFFECTUÉES'), numeric: true),
                    DataColumn(label: Text('SÉANCES ANNULÉES'), numeric: true),
                    DataColumn(label: Text('TAUX')),
                    DataColumn(label: Text('DÉTAIL')),
                  ],
                  rows: [
                    for (final l in lignes)
                      DataRow(
                        cells: [
                          DataCell(Text('${l['matricule'] ?? '—'}')),
                          DataCell(Text('${l['prenom'] ?? '—'}')),
                          DataCell(Text('${l['nom'] ?? '—'}')),
                          DataCell(Text('${l['seances_effectuees'] ?? 0}')),
                          DataCell(
                            Text(
                              '${l['seances_annulees'] ?? 0}',
                              style: TextStyle(
                                fontWeight: FontWeight.w700,
                                color: ((l['seances_annulees'] as num?) ?? 0) > 0
                                    ? AppCouleurs.rouge
                                    : AppCouleurs.texteDoux,
                              ),
                            ),
                          ),
                          DataCell(
                            Pastille(
                              '${noteTexte(l['taux'], decimales: 1)} %',
                              couleur: AppCouleurs.ambre,
                            ),
                          ),
                          DataCell(
                            TextButton.icon(
                              onPressed: () => _chargerDetail(l['enseignant_id'] as int),
                              icon: const Icon(Icons.visibility_outlined, size: 16),
                              label: const Text('Voir le détail'),
                            ),
                          ),
                        ],
                      ),
                  ],
                ),
              ),
            ),
        ],
      ),
    );
  }

  Widget _tuileSeance(Map<String, dynamic> seance) {
    final date = _dateTexte(seance['date'] as String?);
    final jour = '${seance['jour'] ?? ''}';
    final debut = '${seance['debut'] ?? ''}';
    final fin = '${seance['fin'] ?? ''}';
    final ecue = '${seance['ecue_code'] ?? ''}';
    final nom = '${seance['ecue_nom'] ?? ''}';
    final type = '${seance['type_seance'] ?? ''}';
    final salle = '${seance['salle'] ?? ''}';
    final groupe = '${seance['groupe'] ?? ''}';
    final motif = '${seance['motif'] ?? ''}';
    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: AppCouleurs.fond,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppCouleurs.bordure),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 40,
            height: 40,
            decoration: BoxDecoration(
              color: AppCouleurs.rouge.withValues(alpha: 0.10),
              borderRadius: BorderRadius.circular(10),
            ),
            child: const Icon(Icons.event_busy_outlined, color: AppCouleurs.rouge, size: 20),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '$date${jour.isEmpty ? '' : ' · $jour'}${debut.isEmpty ? '' : ' · $debut${fin.isEmpty ? '' : '–$fin'}'}',
                  style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 3),
                Text(
                  ecue.isEmpty ? 'ECUE non renseignée' : '$ecue — $nom',
                  style: const TextStyle(fontSize: 12.5),
                ),
                if (type.isNotEmpty || groupe.isNotEmpty || salle.isNotEmpty)
                  Padding(
                    padding: const EdgeInsets.only(top: 3),
                    child: Text(
                      [if (type.isNotEmpty) type, if (groupe.isNotEmpty) groupe, if (salle.isNotEmpty) salle].join(' · '),
                      style: const TextStyle(fontSize: 11.5, color: AppCouleurs.texteDoux),
                    ),
                  ),
                if (motif.isNotEmpty)
                  Padding(
                    padding: const EdgeInsets.only(top: 4),
                    child: Text(
                      motif,
                      style: const TextStyle(fontSize: 11.5, fontStyle: FontStyle.italic, color: AppCouleurs.texteDoux),
                    ),
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

String _dateTexte(String? iso) {
  if (iso == null || iso.isEmpty) return '—';
  final date = DateTime.tryParse(iso);
  if (date == null) return iso;
  final jour = date.day.toString().padLeft(2, '0');
  final mois = date.month.toString().padLeft(2, '0');
  return '$jour/$mois/${date.year}';
}

class _DialogueDetailSeancesAnnulees extends StatefulWidget {
  final Map<String, dynamic> enseignant;
  final List<Map<String, dynamic>> seances;

  const _DialogueDetailSeancesAnnulees({required this.enseignant, required this.seances});

  @override
  State<_DialogueDetailSeancesAnnulees> createState() => _DialogueDetailSeancesAnnuleesState();
}

class _DialogueDetailSeancesAnnuleesState extends State<_DialogueDetailSeancesAnnulees> {
  final ScrollController _defilement = ScrollController();

  @override
  void dispose() {
    _defilement.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final nom = '${widget.enseignant['nom_complet'] ?? 'Enseignant'}';
    final matricule = '${widget.enseignant['matricule'] ?? ''}';
    final seances = widget.seances;
    return AlertDialog(
      title: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(nom, style: const TextStyle(fontSize: 19, fontWeight: FontWeight.w800)),
          if (matricule.isNotEmpty) ...[
            const SizedBox(height: 3),
            Text(matricule, style: const TextStyle(fontSize: 12, color: AppCouleurs.texteDoux)),
          ],
          const SizedBox(height: 6),
          Pastille('${seances.length} séance(s) annulée(s)', couleur: AppCouleurs.rouge),
        ],
      ),
      content: SizedBox(
        width: 720,
        child: ConstrainedBox(
          constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(context).height * 0.6),
          child: seances.isEmpty
              ? const EtatVide(message: 'Aucune séance annulée pour cet enseignant.', icone: Icons.event_available_outlined)
              : Scrollbar(
                  controller: _defilement,
                  thumbVisibility: true,
                  trackVisibility: true,
                  interactive: true,
                  child: ListView(
                    controller: _defilement,
                    padding: const EdgeInsets.only(right: 10),
                    children: [for (final s in seances) _tuile(s)],
                  ),
                ),
        ),
      ),
      actions: [TextButton(onPressed: () => Navigator.pop(context), child: const Text('Fermer'))],
    );
  }

  Widget _tuile(Map<String, dynamic> seance) {
    final date = _dateTexte(seance['date'] as String?);
    final jour = '${seance['jour'] ?? ''}';
    final debut = '${seance['debut'] ?? ''}';
    final fin = '${seance['fin'] ?? ''}';
    final ecue = '${seance['ecue_code'] ?? ''}';
    final nom = '${seance['ecue_nom'] ?? ''}';
    final type = '${seance['type_seance'] ?? ''}';
    final salle = '${seance['salle'] ?? ''}';
    final groupe = '${seance['groupe'] ?? ''}';
    final motif = '${seance['motif'] ?? ''}';
    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: AppCouleurs.fond,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppCouleurs.bordure),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 40,
            height: 40,
            decoration: BoxDecoration(
              color: AppCouleurs.rouge.withValues(alpha: 0.10),
              borderRadius: BorderRadius.circular(10),
            ),
            child: const Icon(Icons.event_busy_outlined, color: AppCouleurs.rouge, size: 20),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '$date${jour.isEmpty ? '' : ' · $jour'}${debut.isEmpty ? '' : ' · $debut${fin.isEmpty ? '' : '–$fin'}'}',
                  style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 3),
                Text(ecue.isEmpty ? 'ECUE non renseignée' : '$ecue — $nom', style: const TextStyle(fontSize: 12.5)),
                if (type.isNotEmpty || groupe.isNotEmpty || salle.isNotEmpty)
                  Padding(
                    padding: const EdgeInsets.only(top: 3),
                    child: Text(
                      [if (type.isNotEmpty) type, if (groupe.isNotEmpty) groupe, if (salle.isNotEmpty) salle].join(' · '),
                      style: const TextStyle(fontSize: 11.5, color: AppCouleurs.texteDoux),
                    ),
                  ),
                if (motif.isNotEmpty)
                  Padding(
                    padding: const EdgeInsets.only(top: 4),
                    child: Text(motif, style: const TextStyle(fontSize: 11.5, fontStyle: FontStyle.italic, color: AppCouleurs.texteDoux)),
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
