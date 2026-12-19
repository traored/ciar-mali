import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../state/app_state.dart';
import '../widgets/telechargement.dart';

class DocumentsAdminPage extends StatefulWidget {
  const DocumentsAdminPage({super.key});

  @override
  State<DocumentsAdminPage> createState() => _DocumentsAdminPageState();
}

class _DocumentsAdminPageState extends State<DocumentsAdminPage> {
  bool _chargement = true;
  bool _generation = false;
  String? _erreur;
  String _annee = '';
  List<String> _annees = const [];
  String _semestreFiltre = 'tous';
  List<Map<String, dynamic>> _semestresDisponibles = const [];
  List<Map<String, dynamic>> _niveauxDisponibles = const [];
  Set<int> _niveauIds = <int>{};
  int _chargerSeq = 0;

  final _etablissement = TextEditingController(text: 'CIAR-Mali');
  final _structure = TextEditingController();
  final _responsableNom = TextEditingController();
  final _responsableFonction = TextEditingController();
  final _destinataire = TextEditingController(text: 'Direction / Conseil pédagogique');
  final _ville = TextEditingController(text: 'Bamako');
  final _periode = TextEditingController();
  final _faits = TextEditingController();
  final _decisions = TextEditingController();
  final _missions = TextEditingController();
  final _innovations = TextEditingController();
  final _analyse = TextEditingController();
  final _mesures = TextEditingController();
  final _suiviStages = TextEditingController();
  final _assiduite = TextEditingController();
  final _productions = TextEditingController();
  final _projetsValo = TextEditingController();
  final _partenaires = TextEditingController();
  final _communication = TextEditingController();
  final _conclusion = TextEditingController();
  final _prioPedago = TextEditingController();
  final _prioScientifique = TextEditingController();
  final _prioRh = TextEditingController();
  final _prioPartenariale = TextEditingController();
  final _recommandations = TextEditingController();

  List<List<String>> _objectifs = [];
  List<List<String>> _difficultes = [];
  List<List<String>> _planAction = [];
  List<List<String>> _encadrement = [];
  List<List<String>> _recherche = [];
  List<List<String>> _institutionnel = [];
  List<List<String>> _rh = [];
  List<List<String>> _infra = [];
  List<List<String>> _budget = [];

  Map<String, dynamic> _apercu = const {};

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _charger());
  }

  @override
  void dispose() {
    for (final c in [
      _etablissement, _structure, _responsableNom, _responsableFonction, _destinataire,
      _ville, _periode, _faits, _decisions, _missions, _innovations, _analyse, _mesures,
      _suiviStages, _assiduite, _productions, _projetsValo, _partenaires, _communication,
      _conclusion, _prioPedago, _prioScientifique, _prioRh, _prioPartenariale, _recommandations,
    ]) { c.dispose(); }
    super.dispose();
  }

  List<List<String>> _lignes(dynamic brut, int cols) {
    final out = <List<String>>[];
    if (brut is List) {
      for (final item in brut) {
        if (item is Map && item['valeurs'] is List) {
          final vals = (item['valeurs'] as List).map((e) => e.toString()).toList();
          while (vals.length < cols) vals.add('');
          out.add(vals.take(cols).toList());
        } else if (item is List) {
          final vals = item.map((e) => e.toString()).toList();
          while (vals.length < cols) vals.add('');
          out.add(vals.take(cols).toList());
        }
      }
    }
    return out;
  }

  List<Map<String, dynamic>> _lignesToJson(List<List<String>> lignes) {
    return lignes
        .where((l) => l.any((v) => v.trim().isNotEmpty))
        .map((l) => {'valeurs': l})
        .toList();
  }

  Future<void> _charger({String? annee, String? semestre, Set<int>? niveauIds, bool garderFormulaire = false}) async {
    final seq = ++_chargerSeq;
    setState(() { _chargement = true; _erreur = null; });
    try {
      final api = context.read<AppState>().api;
      final anneeEff = annee ?? _annee;
      final semestreEff = semestre ?? _semestreFiltre;
      final niveauxEff = niveauIds ?? _niveauIds;
      final data = await api.get('/documents-admin/rapport-pedagogique/parametres', {
        if (anneeEff.isNotEmpty) 'annee': anneeEff,
        'semestre': semestreEff,
        if (niveauxEff.isNotEmpty) 'niveaux': niveauxEff.join(','),
      });
      if (!mounted || seq != _chargerSeq) return;
      final map = Map<String, dynamic>.from(data as Map);
      _annees = (map['annees_disponibles'] as List? ?? []).map((e) => e.toString()).toList();
      _annee = (map['annee'] ?? annee ?? (_annees.isNotEmpty ? _annees.first : '')).toString();
      _semestresDisponibles = (map['semestres_disponibles'] as List? ?? [])
          .whereType<Map>()
          .map((e) => Map<String, dynamic>.from(e))
          .toList();
      _niveauxDisponibles = (map['niveaux_disponibles'] as List? ?? [])
          .whereType<Map>()
          .map((e) => Map<String, dynamic>.from(e))
          .toList();
      if (semestre == null) {
        _semestreFiltre = (map['semestre_filtre'] ?? _semestreFiltre).toString();
      }
      if (niveauIds == null) {
        _niveauIds = (map['niveau_ids'] as List? ?? [])
            .map((e) => int.tryParse(e.toString()) ?? -1)
            .where((e) => e > 0)
            .toSet();
      }
      if (!garderFormulaire) {
        _etablissement.text = (map['etablissement'] ?? 'CIAR-Mali').toString();
        _structure.text = (map['structure'] ?? map['structure_suggeree'] ?? '').toString();
        _responsableNom.text = (map['responsable_nom'] ?? '').toString();
        _responsableFonction.text = (map['responsable_fonction'] ?? '').toString();
        _destinataire.text = (map['destinataire'] ?? 'Direction / Conseil pédagogique').toString();
        _ville.text = (map['ville_signature'] ?? 'Bamako').toString();
        _periode.text = (map['periode'] ?? '').toString();
        _faits.text = (map['faits_marquants'] ?? '').toString();
        _decisions.text = (map['decisions_attendues'] ?? '').toString();
        _missions.text = (map['missions'] ?? '').toString();
        _innovations.text = (map['innovations_pedagogiques'] ?? '').toString();
        _analyse.text = (map['analyse_resultats'] ?? '').toString();
        _mesures.text = (map['mesures_amelioration'] ?? '').toString();
        _suiviStages.text = (map['suivi_stages'] ?? '').toString();
        _assiduite.text = (map['assiduite'] ?? '').toString();
        _productions.text = (map['productions_scientifiques'] ?? '').toString();
        _projetsValo.text = (map['projets_valorisation'] ?? '').toString();
        _partenaires.text = (map['partenaires'] ?? '').toString();
        _communication.text = (map['communication'] ?? '').toString();
        _conclusion.text = (map['conclusion'] ?? '').toString();
        _prioPedago.text = (map['priorites_pedagogique'] ?? '').toString();
        _prioScientifique.text = (map['priorites_scientifique'] ?? '').toString();
        _prioRh.text = (map['priorites_rh'] ?? '').toString();
        _prioPartenariale.text = (map['priorites_partenariale'] ?? '').toString();
        final recos = (map['recommandations'] as List? ?? []).map((e) => e.toString()).where((e) => e.trim().isNotEmpty).toList();
        _recommandations.text = recos.join('\n');
        _objectifs = _lignes(map['objectifs_assignes'], 4);
        _difficultes = _lignes(map['difficultes'], 6);
        _planAction = _lignes(map['plan_action'], 6);
        _encadrement = _lignes((map['encadrement'] as Map?)?['lignes'], 5);
        _recherche = _lignes((map['recherche'] as Map?)?['lignes'], 5);
        _institutionnel = _lignes((map['institutionnel'] as Map?)?['lignes'], 5);
        _rh = _lignes((map['ressources_humaines'] as Map?)?['lignes'], 4);
        _infra = _lignes((map['infrastructures'] as Map?)?['lignes'], 4);
        _budget = _lignes((map['budget'] as Map?)?['lignes'], 5);
      }
      _apercu = Map<String, dynamic>.from(map['apercu_stats'] as Map? ?? const {});
    } catch (e) {
      if (seq == _chargerSeq) _erreur = e.toString();
    } finally {
      if (mounted && seq == _chargerSeq) setState(() { _chargement = false; });
    }
  }

  Map<String, dynamic> _payload() {
    return {
      'etablissement': _etablissement.text.trim(),
      'structure': _structure.text.trim(),
      'responsable_nom': _responsableNom.text.trim(),
      'responsable_fonction': _responsableFonction.text.trim(),
      'destinataire': _destinataire.text.trim(),
      'ville_signature': _ville.text.trim(),
      'annee': _annee,
      'semestre_filtre': _semestreFiltre,
      'niveau_ids': _niveauIds.toList(),
      'periode': _periode.text.trim(),
      'faits_marquants': _faits.text.trim(),
      'decisions_attendues': _decisions.text.trim(),
      'missions': _missions.text.trim(),
      'objectifs_assignes': _lignesToJson(_objectifs),
      'innovations_pedagogiques': _innovations.text.trim(),
      'analyse_resultats': _analyse.text.trim(),
      'mesures_amelioration': _mesures.text.trim(),
      'encadrement': {'texte': _suiviStages.text.trim(), 'lignes': _lignesToJson(_encadrement)},
      'suivi_stages': _suiviStages.text.trim(),
      'assiduite': _assiduite.text.trim(),
      'recherche': {'lignes': _lignesToJson(_recherche)},
      'productions_scientifiques': _productions.text.trim(),
      'projets_valorisation': _projetsValo.text.trim(),
      'institutionnel': {'lignes': _lignesToJson(_institutionnel)},
      'partenaires': _partenaires.text.trim(),
      'communication': _communication.text.trim(),
      'ressources_humaines': {'lignes': _lignesToJson(_rh)},
      'infrastructures': {'lignes': _lignesToJson(_infra)},
      'budget': {'lignes': _lignesToJson(_budget)},
      'difficultes': _lignesToJson(_difficultes),
      'plan_action': _lignesToJson(_planAction),
      'priorites_pedagogique': _prioPedago.text.trim(),
      'priorites_scientifique': _prioScientifique.text.trim(),
      'priorites_rh': _prioRh.text.trim(),
      'priorites_partenariale': _prioPartenariale.text.trim(),
      'conclusion': _conclusion.text.trim(),
      'recommandations': _recommandations.text.split('\n').map((e) => e.trim()).where((e) => e.isNotEmpty).toList(),
    };
  }

  Future<void> _enregistrer() async {
    try {
      final api = context.read<AppState>().api;
      await api.put('/documents-admin/rapport-pedagogique/parametres?annee=' + Uri.encodeComponent(_annee), _payload());
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Paramètres enregistrés.')));
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Erreur: $e')));
    }
  }

  Future<void> _generer() async {
    setState(() { _generation = true; });
    try {
      final api = context.read<AppState>().api;
      final bytes = await api.octetsPost('/documents-admin/rapport-pedagogique/generer', body: _payload());
      final nom = 'rapport_pedagogique_${_annee.replaceAll('/', '-')}.docx';
      telechargerOctets(bytes, nom, 'application/vnd.openxmlformats-officedocument.wordprocessingml.document');
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Erreur: $e')));
    } finally {
      if (mounted) setState(() { _generation = false; });
    }
  }

  Widget _champ(String label, TextEditingController c, {int maxLines = 1, String? hint}) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: TextField(
        controller: c,
        maxLines: maxLines,
        decoration: InputDecoration(labelText: label, hintText: hint, border: const OutlineInputBorder(), isDense: true),
      ),
    );
  }

  Widget _section(String titre, List<Widget> children, {String? aide}) {
    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: ExpansionTile(
        tilePadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
        childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
        title: Text(titre, style: const TextStyle(fontWeight: FontWeight.w600)),
        subtitle: aide == null ? null : Text(aide, style: const TextStyle(fontSize: 12)),
        children: children,
      ),
    );
  }

  Widget _tableEditor(String titre, List<String> colonnes, List<List<String>> lignes, void Function(List<List<String>>) onChanged) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Expanded(child: Text(titre, style: const TextStyle(fontWeight: FontWeight.w600))),
            TextButton.icon(
              onPressed: () {
                final copie = lignes.map((e) => List<String>.from(e)).toList();
                copie.add(List<String>.filled(colonnes.length, ''));
                onChanged(copie);
              },
              icon: const Icon(Icons.add, size: 18),
              label: const Text('Ajouter une ligne'),
            ),
          ],
        ),
        if (lignes.isEmpty)
          const Padding(
            padding: EdgeInsets.only(bottom: 8),
            child: Text('Aucune ligne (le rapport utilisera une valeur par défaut).', style: TextStyle(fontSize: 12, color: Colors.black54)),
          ),
        for (int i = 0; i < lignes.length; i++)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                for (int j = 0; j < colonnes.length; j++)
                  Expanded(
                    child: Padding(
                      padding: const EdgeInsets.only(right: 8),
                      child: TextFormField(
                        key: ValueKey('t---'),
                        initialValue: lignes[i][j],
                        decoration: InputDecoration(labelText: colonnes[j], border: const OutlineInputBorder(), isDense: true),
                        onChanged: (v) {
                          lignes[i][j] = v;
                        },
                      ),
                    ),
                  ),
                IconButton(
                  tooltip: 'Supprimer',
                  onPressed: () {
                    final copie = lignes.map((e) => List<String>.from(e)).toList();
                    copie.removeAt(i);
                    onChanged(copie);
                  },
                  icon: const Icon(Icons.delete_outline),
                ),
              ],
            ),
          ),
        const SizedBox(height: 8),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    if (_chargement) {
      return const Center(child: CircularProgressIndicator());
    }
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        Row(
          children: [
            const Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Documents administratifs', style: TextStyle(fontSize: 24, fontWeight: FontWeight.bold)),
                  SizedBox(height: 4),
                  Text('Génération de rapports administratifs (données auto + sections paramétrables).', style: TextStyle(color: Colors.black54)),
                ],
              ),
            ),
            SizedBox(
              width: 220,
              child: DropdownButtonFormField<String>(
                initialValue: _annee.isEmpty ? null : _annee,
                decoration: const InputDecoration(labelText: 'Année universitaire', border: OutlineInputBorder(), isDense: true),
                items: [for (final a in _annees) DropdownMenuItem(value: a, child: Text(a))],
                onChanged: (v) {
                  if (v == null) return;
                  setState(() {
                    _annee = v;
                    _niveauIds = <int>{};
                  });
                  // Changement d'année: réinitialiser les niveaux aux niveaux de l'année.
                  _charger(annee: v, garderFormulaire: true);
                },
              ),
            ),
            const SizedBox(width: 12),
            FilledButton.icon(onPressed: _generation ? null : _generer, icon: _generation ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.description_outlined), label: const Text('Générer le rapport (DOCX)')),
            const SizedBox(width: 8),
            OutlinedButton.icon(onPressed: _enregistrer, icon: const Icon(Icons.save_outlined), label: const Text('Enregistrer les paramètres')),
          ],
        ),
        const SizedBox(height: 12),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('Périmètre du rapport', style: TextStyle(fontWeight: FontWeight.w600)),
                const SizedBox(height: 10),
                Wrap(
                  spacing: 12,
                  runSpacing: 12,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    SizedBox(
                      width: 320,
                      child: DropdownButtonFormField<String>(
                        value: _semestreFiltre,
                        decoration: const InputDecoration(labelText: 'Semestres', border: OutlineInputBorder(), isDense: true),
                        items: [
                          const DropdownMenuItem(value: 'tous', child: Text('Tous les semestres')),
                          const DropdownMenuItem(value: 'impairs', child: Text('Semestres impairs (1,3,5,7,9)')),
                          const DropdownMenuItem(value: 'pairs', child: Text('Semestres pairs (2,4,6,8,10)')),
                          for (final s in _semestresDisponibles)
                            DropdownMenuItem(
                              value: 'semestre:${s['id']}',
                              child: Text((s['nom'] ?? 'Semestre').toString()),
                            ),
                        ],
                        onChanged: (v) {
                          if (v == null) return;
                          setState(() {
                            _semestreFiltre = v;
                            _niveauIds = <int>{};
                          });
                          // Changement de semestre : réinitialiser les niveaux aux niveaux du semestre.
                          _charger(annee: _annee, semestre: v, garderFormulaire: true);
                        },
                      ),
                    ),
                    TextButton.icon(
                      onPressed: () {
                        final tous = _niveauxDisponibles
                            .map((n) => int.tryParse('${n['id']}') ?? -1)
                            .where((e) => e > 0)
                            .toSet();
                        setState(() => _niveauIds = tous);
                        _charger(annee: _annee, semestre: _semestreFiltre, niveauIds: tous, garderFormulaire: true);
                      },
                      icon: const Icon(Icons.select_all, size: 18),
                      label: const Text('Tous les niveaux'),
                    ),
                    TextButton.icon(
                      onPressed: () {
                        final vide = <int>{};
                        setState(() => _niveauIds = vide);
                        _charger(annee: _annee, semestre: _semestreFiltre, niveauIds: vide, garderFormulaire: true);
                      },
                      icon: const Icon(Icons.clear, size: 18),
                      label: const Text('Aucun filtre niveau'),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                if (_niveauxDisponibles.isEmpty)
                  const Text('Aucun niveau disponible.', style: TextStyle(fontSize: 12, color: Colors.black54))
                else
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      for (final n in _niveauxDisponibles)
                        FilterChip(
                          label: Text((n['nom'] ?? '').toString()),
                          selected: _niveauIds.contains(int.tryParse('${n['id']}') ?? -1),
                          onSelected: (sel) {
                            final id = int.tryParse('${n['id']}') ?? -1;
                            if (id <= 0) return;
                            final next = Set<int>.from(_niveauIds);
                            if (sel) {
                              next.add(id);
                            } else {
                              next.remove(id);
                            }
                            setState(() => _niveauIds = next);
                            _charger(annee: _annee, semestre: _semestreFiltre, niveauIds: next, garderFormulaire: true);
                          },
                        ),
                    ],
                  ),
                const SizedBox(height: 6),
                const Text('Le taux de réussite est calculé sur les délibérations finales des semestres sélectionnés (tous les semestres sélectionnés doivent être validés).', style: TextStyle(fontSize: 12, color: Colors.black54)),
              ],
            ),
          ),
        ),
        if (_erreur != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(_erreur!, style: const TextStyle(color: Colors.red))),
        const SizedBox(height: 12),
        Card(
          color: const Color(0xFFF8FAFC),
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Wrap(
              spacing: 18,
              runSpacing: 8,
              children: [
                _stat('Enseignants', '${_apercu['nb_enseignants'] ?? '-'}'),
                _stat('Inscrits', '${_apercu['nb_inscrits'] ?? '-'}'),
                _stat('Heures prévues', '${_apercu['h_prevues'] ?? '-'} h'),
                _stat('Heures réalisées', '${_apercu['h_realisees'] ?? '-'} h'),
                _stat("Taux d'exécution", '${_apercu['taux_exec'] ?? '-'} %'),
                _stat('Taux de réussite', '${_apercu['taux_reussite_global'] ?? '-'} %'),
                _stat('Évaluations', '${_apercu['nb_evals'] ?? '-'}'),
              ],
            ),
          ),
        ),
        const SizedBox(height: 8),
        const Text('Les sections marquées "auto" sont préremplies depuis les données du système. Les sections sans données système sont paramétrables ci-dessous.', style: TextStyle(color: Colors.black54)),
        const SizedBox(height: 12),

        _section('Informations générales (auto + paramétrable)', [
          _champ('Établissement', _etablissement),
          _champ('Structure concernée (département/filière/service)', _structure),
          Row(children: [Expanded(child: _champ('Responsable du rapport (nom)', _responsableNom)), const SizedBox(width: 10), Expanded(child: _champ('Fonction du responsable', _responsableFonction))]),
          Row(children: [Expanded(child: _champ('Période couverte (ex: Semestre 1 / Année universitaire)', _periode)), const SizedBox(width: 10), Expanded(child: _champ('Destinataire', _destinataire))]),
          Row(children: [Expanded(child: _champ('Ville de signature', _ville)), const SizedBox(width: 10), const Expanded(child: SizedBox())]),
        ]),
        _section('1. Synthèse exécutive (paramétrable)', [
          _champ('Faits marquants (3-5 points)', _faits, maxLines: 4),
          _champ('Décisions / appuis attendus', _decisions, maxLines: 3),
        ]),
        _section('2. Présentation de la structure (auto + paramétrable)', [
          _champ('Missions et organisation', _missions, maxLines: 3),
          _tableEditor('Objectifs assignés', ['Objectif', 'Résultat attendu', 'Responsable', 'Échéance'], _objectifs, (v) => setState(() => _objectifs = v)),
        ]),
        _section('3. Bilan pédagogique (auto depuis séances/affectations)', [
          const Text('Exécution des enseignements, répartition CM/TD/TP et indicateurs calculés automatiquement depuis les séances et affectations.', style: TextStyle(color: Colors.black54)),
          const SizedBox(height: 8),
          _champ('Innovations pédagogiques', _innovations, maxLines: 3),
        ]),
        _section('4. Résultats académiques (auto + paramétrable)', [
          const Text('Effectifs/résultats calculés automatiquement depuis les inscriptions et délibérations.', style: TextStyle(color: Colors.black54)),
          const SizedBox(height: 8),
          _champ('Analyse des résultats', _analyse, maxLines: 3),
          _champ("Mesures d'amélioration", _mesures, maxLines: 3),
        ]),
        _section('5. Encadrement, accompagnement et vie étudiante (paramétrable)', [
          _champ('Suivi des stages et mémoires', _suiviStages, maxLines: 3),
          _champ('Assiduité et accompagnement', _assiduite, maxLines: 3),
          _tableEditor('Activités d\'encadrement / vie étudiante', ['Activité', 'Public concerné', 'Effectif', 'Responsable', 'Résultats / observations'], _encadrement, (v) => setState(() => _encadrement = v)),
        ], aide: 'Section non calculée automatiquement : à renseigner.'),
        _section('6. Activités scientifiques et de recherche (paramétrable)', [
          _champ('Productions scientifiques', _productions, maxLines: 3),
          _champ('Projets et valorisation', _projetsValo, maxLines: 3),
          _tableEditor('Activités scientifiques / recherche', ['Type d\'activité', 'Intitulé / thème', 'Participants', 'Date', 'Résultats / livrables'], _recherche, (v) => setState(() => _recherche = v)),
        ], aide: 'Section non calculée automatiquement : à renseigner.'),
        _section('7. Activités institutionnelles, partenariales et administratives (paramétrable)', [
          _champ('Relations avec les partenaires', _partenaires, maxLines: 3),
          _champ('Communication et rayonnement', _communication, maxLines: 3),
          _tableEditor('Activités institutionnelles / partenariales', ['Activité / événement', 'Rôle de la structure', 'Date', 'Participants', 'Résultat / suite'], _institutionnel, (v) => setState(() => _institutionnel = v)),
        ], aide: 'Section non calculée automatiquement : à renseigner.'),
        _section('8. Ressources humaines, matérielles et financières (paramétrable)', [
          _tableEditor('Ressources humaines', ['Catégorie', 'Effectif disponible', 'Besoins estimés', 'Écart / observations'], _rh, (v) => setState(() => _rh = v)),
          _tableEditor('Infrastructures et équipements', ['Ressource', 'État / disponibilité', 'Besoins / insuffisances', 'Action proposée'], _infra, (v) => setState(() => _infra = v)),
          _tableEditor('Exécution budgétaire (si applicable)', ['Rubrique', 'Budget prévu', 'Engagé', 'Payé', 'Écart'], _budget, (v) => setState(() => _budget = v)),
        ], aide: 'Section non calculée automatiquement : à renseigner (les effectifs enseignants sont préremplis).'),
        _section('9. Difficultés, risques et mesures correctives (paramétrable)', [
          _tableEditor('Difficultés / risques', ['Difficulté / risque', 'Conséquence', 'Priorité', 'Mesure corrective', 'Responsable', 'Échéance'], _difficultes, (v) => setState(() => _difficultes = v)),
        ]),
        _section('11. Plan d\'action et perspectives (paramétrable)', [
          _tableEditor('Plan d\'action', ['Action prioritaire', 'Résultat attendu', 'Indicateur', 'Responsable', 'Ressources nécessaires', 'Échéance'], _planAction, (v) => setState(() => _planAction = v)),
          _champ('Priorité pédagogique', _prioPedago),
          _champ('Priorité scientifique', _prioScientifique),
          _champ('Priorité RH / équipements', _prioRh),
          _champ('Priorité partenariale / institutionnelle', _prioPartenariale),
        ]),
        _section('12. Conclusion et recommandations (paramétrable)', [
          _champ('Conclusion', _conclusion, maxLines: 4),
          _champ('Recommandations (une par ligne)', _recommandations, maxLines: 5, hint: 'Recommandation 1...\nRecommandation 2...'),
        ]),
        const SizedBox(height: 12),
        Row(
          children: [
            FilledButton.icon(onPressed: _generation ? null : _generer, icon: const Icon(Icons.description_outlined), label: const Text('Générer le rapport (DOCX)')),
            const SizedBox(width: 8),
            OutlinedButton.icon(onPressed: _enregistrer, icon: const Icon(Icons.save_outlined), label: const Text('Enregistrer les paramètres')),
          ],
        ),
        const SizedBox(height: 30),
      ],
    );
  }

  Widget _stat(String label, String value) {
    return SizedBox(
      width: 130,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(value, style: const TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
          Text(label, style: const TextStyle(fontSize: 12, color: Colors.black54)),
        ],
      ),
    );
  }
}
