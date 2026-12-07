import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../state/app_state.dart';
import '../theme.dart';
import '../widgets/ui.dart';

class AttestationsChargesPage extends StatefulWidget {
  const AttestationsChargesPage({super.key});

  @override
  State<AttestationsChargesPage> createState() => _AttestationsChargesPageState();
}

class _AttestationsChargesPageState extends State<AttestationsChargesPage> {
  bool _chargement = true;
  String? _erreur;
  Map<String, dynamic>? _donnees;
  String? _annee;
  String? _parite; // null = tous, 'impairs', 'pairs'
  final _recherche = TextEditingController();
  String _filtre = '';

  @override
  void initState() {
    super.initState();
    _annee = _anneeCourante();
    _parite = _pariteCourante();
    WidgetsBinding.instance.addPostFrameCallback((_) => _charger());
  }

  @override
  void dispose() {
    _recherche.dispose();
    super.dispose();
  }

  String _anneeCourante() {
    final now = DateTime.now();
    final debut = now.month >= 9 ? now.year : now.year - 1;
    return '$debut-${debut + 1}';
  }

  String _pariteCourante() {
    final m = DateTime.now().month;
    // Semestres impairs (1,3,5,7,9) : sept.-jan. ; pairs (2,4,6,8,10) : fev.-aout.
    return (m >= 9 || m <= 1) ? 'impairs' : 'pairs';
  }

  List<String> get _annees {
    final now = DateTime.now();
    final debut = now.month >= 9 ? now.year : now.year - 1;
    return [for (var i = -2; i <= 2; i++) '${debut + i}-${debut + i + 1}'];
  }

  Future<void> _charger() async {
    setState(() {
      _chargement = true;
      _erreur = null;
    });
    try {
      final app = context.read<AppState>();
      final donnees = await app.api.get('/heures/attestations', {
        if (_annee != null) 'annee': _annee,
        if (_parite != null && _parite!.isNotEmpty) 'parite': _parite,
      });
      if (!mounted) return;
      setState(() => _donnees = Map<String, dynamic>.from(donnees as Map));
    } catch (e) {
      if (!mounted) return;
      setState(() => _erreur = e.toString());
    } finally {
      if (mounted) setState(() => _chargement = false);
    }
  }

  List<Map<String, dynamic>> get _lignes {
    final lignes = (_donnees?['lignes'] as List?) ?? const [];
    return lignes.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList();
  }

  List<Map<String, dynamic>> get _lignesFiltrees {
    final cible = _filtre.trim().toLowerCase();
    if (cible.isEmpty) return _lignes;
    return _lignes.where((l) {
      final texte = '${l['matricule'] ?? ''} ${l['prenom'] ?? ''} ${l['nom'] ?? ''} ${l['nom_complet'] ?? ''} ${l['grade'] ?? ''}'.toLowerCase();
      return texte.contains(cible);
    }).toList();
  }

  Future<void> _telecharger(Map<String, dynamic> ligne) async {
    final app = context.read<AppState>();
    final id = ligne['enseignant_id'];
    if (id is! int) return;
    try {
      final octets = await app.api.octets('/heures/attestations/$id/pdf', {
        if (_annee != null) 'annee': _annee,
        if (_parite != null && _parite!.isNotEmpty) 'parite': _parite,
      });
      final nom = (ligne['nom_complet'] ?? 'enseignant').toString().replaceAll(' ', '_');
      final an = (_annee ?? 'annee').replaceAll('/', '-');
      telechargerOctets(octets, 'attestation_charges_${nom}_$an.pdf', 'application/pdf');
      if (mounted) afficherMessage(context, 'Attestation PDF téléchargée.');
    } catch (e) {
      if (mounted) afficherMessage(context, e.toString(), erreur: true);
    }
  }

  Future<void> _telechargerWord(Map<String, dynamic> ligne) async {
    final app = context.read<AppState>();
    final id = ligne['enseignant_id'];
    if (id is! int) return;
    try {
      final octets = await app.api.octets('/heures/attestations/$id/docx', {
        if (_annee != null) 'annee': _annee,
        if (_parite != null && _parite!.isNotEmpty) 'parite': _parite,
      });
      final nom = (ligne['nom_complet'] ?? 'enseignant').toString().replaceAll(' ', '_');
      final an = (_annee ?? 'annee').replaceAll('/', '-');
      telechargerOctets(octets, 'attestation_charges_${nom}_$an.docx', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document');
      if (mounted) afficherMessage(context, 'Attestation Word téléchargée.');
    } catch (e) {
      if (mounted) afficherMessage(context, e.toString(), erreur: true);
    }
  }

  void _voirDetail(Map<String, dynamic> ligne) {
    final ecues = ((ligne['ecues'] as List?) ?? const [])
        .whereType<Map>()
        .map((e) => Map<String, dynamic>.from(e))
        .where((e) => ((e['effectuees'] as num?)?.toDouble() ?? 0) > 0 || ((e['planifiees'] as num?)?.toDouble() ?? 0) > 0)
        .toList();
    showDialog<void>(
      context: context,
      builder: (context) => AlertDialog(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('${ligne['nom_complet'] ?? ''}', style: const TextStyle(fontSize: 19, fontWeight: FontWeight.w800)),
            const SizedBox(height: 4),
            Text('${ligne['grade'] ?? ''}  •  ${ligne['matricule'] ?? ''}', style: const TextStyle(fontSize: 12, color: AppCouleurs.texteDoux)),
            const SizedBox(height: 8),
            Pastille('${_formatHeures(ligne['heures_effectuees'])} h effectuées', couleur: AppCouleurs.vert),
          ],
        ),
        content: SizedBox(
          width: 860,
          child: ConstrainedBox(
            constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(context).height * 0.62),
            child: ecues.isEmpty
                ? const EtatVide(message: 'Aucune heure effectuée enregistrée.', icone: Icons.event_busy_outlined)
                : Scrollbar(
                    thumbVisibility: true,
                    child: SingleChildScrollView(
                      child: SingleChildScrollView(
                        scrollDirection: Axis.horizontal,
                        child: DataTable(
                          columnSpacing: 18,
                          horizontalMargin: 12,
                          columns: const [
                            DataColumn(label: Text('CODE ECUE')),
                            DataColumn(label: Text('INTITULÉ')),
                            DataColumn(label: Text('SEMESTRE')),
                            DataColumn(label: Text('CM EFF. (h)'), numeric: true),
                            DataColumn(label: Text('TD EFF. (h)'), numeric: true),
                            DataColumn(label: Text('TP EFF. (h)'), numeric: true),
                            DataColumn(label: Text('TOTAL EFF. (h)'), numeric: true),
                          ],
                          rows: [
                            for (final e in ecues)
                              DataRow(cells: [
                                DataCell(Text('${e['code'] ?? ''}')),
                                DataCell(SizedBox(width: 260, child: Text('${e['nom'] ?? ''}', overflow: TextOverflow.ellipsis))),
                                DataCell(Text('${e['semestre'] ?? ''}')),
                                DataCell(Text(_formatHeures(e['cm_effectuees']))),
                                DataCell(Text(_formatHeures(e['td_effectuees']))),
                                DataCell(Text(_formatHeures(e['tp_effectuees']))),
                                DataCell(Text(_formatHeures(e['effectuees']), style: const TextStyle(fontWeight: FontWeight.w700, color: AppCouleurs.vert))),
                              ]),
                          ],
                        ),
                      ),
                    ),
                  ),
          ),
        ),
        actions: [
          if (context.read<AppState>().peutModifier)
            TextButton.icon(
              onPressed: () => _telechargerWord(ligne),
              icon: const Icon(Icons.description_outlined, size: 18),
              label: const Text('Word'),
            ),
          TextButton.icon(
            onPressed: () => _telecharger(ligne),
            icon: const Icon(Icons.picture_as_pdf_outlined, size: 18),
            label: const Text('PDF'),
          ),
          TextButton(onPressed: () => Navigator.pop(context), child: const Text('Fermer')),
        ],
      ),
    );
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
            titre: 'Attestations',
            sousTitre: estEnseignantSimple
                ? "Votre attestation de charges d'enseignement."
                : "Attestations de charges d'enseignement par enseignant.",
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
                                SizedBox(
                  width: 220,
                  child: DropdownButtonFormField<String>(
                    value: _annee,
                    decoration: const InputDecoration(labelText: 'Année universitaire'),
                    items: [for (final a in _annees) DropdownMenuItem(value: a, child: Text(a))],
                    onChanged: (v) {
                      setState(() => _annee = v);
                      _charger();
                    },
                  ),
                ),
                SizedBox(
                  width: 320,
                  child: DropdownButtonFormField<String?>(
                    value: _parite,
                    decoration: const InputDecoration(labelText: 'Semestres'),
                    items: const [
                      DropdownMenuItem<String?>(value: null, child: Text('Tous les semestres')),
                      DropdownMenuItem<String?>(value: 'impairs', child: Text('Semestres impairs (1, 3, 5, 7, 9)')),
                      DropdownMenuItem<String?>(value: 'pairs', child: Text('Semestres pairs (2, 4, 6, 8, 10)')),
                    ],
                    onChanged: (v) {
                      setState(() => _parite = v);
                      _charger();
                    },
                  ),
                ),
                Pastille('${_donnees?['totaux']?['enseignants'] ?? _lignes.length} enseignant(s)'),
                Pastille('${_formatHeures(_donnees?['totaux']?['heures_effectuees'])} h effectuées', couleur: AppCouleurs.vert),
              ],
            ),
          ),
          if (_erreur != null) ...[
            const SizedBox(height: 14),
            Text(_erreur!, style: const TextStyle(color: AppCouleurs.rouge)),
          ],
          const SizedBox(height: 16),
          if (_chargement)
            const Padding(padding: EdgeInsets.symmetric(vertical: 60), child: Center(child: CircularProgressIndicator()))
          else if (estEnseignantSimple)
            _vueEnseignant()
          else
            _vueListe(),
        ],
      ),
    );
  }

  Widget _vueEnseignant() {
    final lignes = _lignes;
    if (lignes.isEmpty) {
      return const CarteSection(child: EtatVide(message: 'Aucune donnée disponible pour cette année.', icone: Icons.description_outlined));
    }
    final l = lignes.first;
    return CarteSection(
      titre: '${l['nom_complet'] ?? ''}',
      sousTitre: '${l['grade'] ?? ''} • ${l['matricule'] ?? ''}',
      action: FilledButton.icon(
        onPressed: () => _telecharger(l),
        icon: const Icon(Icons.download_outlined, size: 18),
        label: const Text("Télécharger l'attestation"),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Wrap(spacing: 10, runSpacing: 10, children: [
            Pastille('${_formatHeures(l['heures_effectuees'])} h effectuées', couleur: AppCouleurs.vert),
          ]),
          const SizedBox(height: 14),
          Align(
            alignment: Alignment.centerLeft,
            child: OutlinedButton.icon(
              onPressed: () => _voirDetail(l),
              icon: const Icon(Icons.visibility_outlined, size: 18),
              label: const Text('Voir le détail des ECUE'),
            ),
          ),
        ],
      ),
    );
  }

  Widget _vueListe() {
    final lignes = _lignesFiltrees;
    return CarteSection(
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
            const EtatVide(message: 'Aucun enseignant trouvé pour ce filtre.', icone: Icons.search_off_outlined)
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
                    DataColumn(label: Text('GRADE')),
                    DataColumn(label: Text('HEURES EFFECTUÉES'), numeric: true),
                    DataColumn(label: Text('DÉTAIL')),
                    DataColumn(label: Text('ATTESTATION')),
                  ],
                  rows: [
                    for (final l in lignes)
                      DataRow(cells: [
                        DataCell(Text('${l['matricule'] ?? '—'}')),
                        DataCell(Text('${l['prenom'] ?? '—'}')),
                        DataCell(Text('${l['nom'] ?? '—'}')),
                        DataCell(Text('${l['grade'] ?? '—'}')),
                        DataCell(Text(_formatHeures(l['heures_effectuees']), style: const TextStyle(fontWeight: FontWeight.w700))),
                        DataCell(IconButton(
                          tooltip: 'Voir le détail',
                          onPressed: () => _voirDetail(l),
                          icon: const Icon(Icons.visibility_outlined),
                        )),
                        DataCell(Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            IconButton(
                              tooltip: "Télécharger l'attestation (PDF)",
                              onPressed: () => _telecharger(l),
                              icon: const Icon(Icons.picture_as_pdf_outlined),
                            ),
                            IconButton(
                              tooltip: "Télécharger l'attestation (Word)",
                              onPressed: () => _telechargerWord(l),
                              icon: const Icon(Icons.description_outlined),
                            ),
                          ],
                        )),
                      ]),
                  ],
                ),
              ),
            ),
        ],
      ),
    );
  }
}

String _formatHeures(dynamic valeur) {
  final n = (valeur as num?)?.toDouble() ?? 0;
  if (n == n.roundToDouble()) return n.toInt().toString();
  return n.toStringAsFixed(1).replaceAll('.', ',');
}
