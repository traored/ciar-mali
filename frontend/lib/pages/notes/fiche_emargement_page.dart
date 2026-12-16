import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../state/app_state.dart';
import '../../theme.dart';
import '../../widgets/ui.dart';
import 'commun.dart';

/// Fiche d'émargement : liste des étudiants à signer, exportable en CSV/PDF.
///
/// Réservé aux administrateurs, gestionnaires et superviseurs.
class FicheEmargementPage extends StatefulWidget {
  const FicheEmargementPage({super.key});

  @override
  State<FicheEmargementPage> createState() => _FicheEmargementPageState();
}

class _FicheEmargementPageState extends State<FicheEmargementPage> {
  String _annee = '';
  int? _semestreId;
  int? _filiereId;
  int? _niveauId;
  int? _ecueId;
  int _session = 1;
  String _typeFiche = 'examen';
  bool _exportEnCours = false;
  bool _initialise = false;
  bool _chargementEcues = false;
  List<Map<String, dynamic>> _ecues = [];

  List<String> _annees(AppState app) {
    final valeurs = <String>{
      for (final semestre in app.semestresTous)
        '${semestre['annee'] ?? ''}',
      for (final semestre in app.semestres) '${semestre['annee'] ?? ''}',
    }..remove('');
    final liste = valeurs.toList()..sort((a, b) => b.compareTo(a));
    return liste;
  }

  List<Map<String, dynamic>> _semestres(AppState app) => app.semestresTous.isNotEmpty
      ? app.semestresTous
      : app.semestres;

  List<Map<String, dynamic>> _niveauxReference(AppState app) =>
      app.niveauxTous.isNotEmpty ? app.niveauxTous : app.niveaux;

  /// Semestres de l'année universitaire sélectionnée.
  List<Map<String, dynamic>> _semestresPourAnnee(AppState app) {
    final liste = _semestres(app);
    if (_annee.isEmpty) return liste;
    return liste
        .where((semestre) => '${semestre['annee'] ?? ''}' == _annee)
        .toList();
  }

  /// Filières concernées par le semestre sélectionné (via ses UE).
  List<Map<String, dynamic>> _filieresPourSemestre(AppState app) {
    if (_semestreId == null) return app.filieres;
    final idsNiveaux = <int>{};
    for (final ue in app.ues) {
      if (ue['semestre_id'] != _semestreId) continue;
      final ids = ue['niveau_ids'];
      if (ids is List && ids.isNotEmpty) {
        idsNiveaux.addAll(ids.whereType<int>());
      } else if (ue['niveau_id'] is int) {
        idsNiveaux.add(ue['niveau_id'] as int);
      }
    }
    if (idsNiveaux.isEmpty) return app.filieres;
    final idsFilieres = _niveauxReference(app)
        .where((niveau) => idsNiveaux.contains(niveau['id']))
        .map((niveau) => niveau['filiere_id'])
        .whereType<int>()
        .toSet();
    return app.filieres
        .where((filiere) => idsFilieres.contains(filiere['id']))
        .toList();
  }

  /// Niveaux de la filière sélectionnée.
  List<Map<String, dynamic>> _niveauxPourFiliere(AppState app) {
    final liste = _niveauxReference(app);
    if (_filiereId == null) return liste;
    return liste
        .where((niveau) => niveau['filiere_id'] == _filiereId)
        .toList();
  }

  Map<String, dynamic> _filtres() => {
        if (_annee.isNotEmpty) 'annee': _annee,
        if (_semestreId != null) 'semestre_id': _semestreId,
        if (_filiereId != null) 'filiere_id': _filiereId,
        if (_niveauId != null) 'niveau_id': _niveauId,
      };

  Map<String, dynamic> _parametres() => {
        ..._filtres(),
        'session': _session,
        'type_fiche': _typeFiche,
        if (_ecueId != null) 'ecue_id': _ecueId,
      };

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (!_initialise) {
      _initialise = true;
      _chargerEcues();
    }
  }

  Future<void> _chargerEcues() async {
    final app = context.read<AppState>();
    setState(() => _chargementEcues = true);
    try {
      final liste = await app.api.liste(
        '/notes/emargements/ecues',
        _filtres(),
      );
      if (!mounted) return;
      setState(() {
        _ecues = liste;
        if (_ecueId != null && !liste.any((e) => e['id'] == _ecueId)) {
          _ecueId = null;
        }
      });
    } catch (_) {
      if (mounted) setState(() => _ecues = []);
    } finally {
      if (mounted) setState(() => _chargementEcues = false);
    }
  }

  void _changerFiltre(
    void Function() changement, {
    bool reinitialiserSemestre = false,
    bool reinitialiserFiliere = false,
    bool reinitialiserNiveau = false,
  }) {
    setState(() {
      changement();
      if (reinitialiserSemestre) {
        _semestreId = null;
        _filiereId = null;
        _niveauId = null;
      }
      if (reinitialiserFiliere) {
        _filiereId = null;
        _niveauId = null;
      }
      if (reinitialiserNiveau) {
        _niveauId = null;
      }
      _ecues = [];
      _ecueId = null;
    });
    _chargerEcues();
  }

  Future<void> _exporter(String format) async {
    final app = context.read<AppState>();
    setState(() => _exportEnCours = true);
    try {
      final extension = format == 'csv' ? 'csv' : 'pdf';
      final mime = format == 'csv'
          ? 'text/csv;charset=utf-8'
          : 'application/pdf';
      final suffixe = _annee.isEmpty ? 'toutes' : _annee.replaceAll('/', '-');
      await telechargerDepuisApi(
        context,
        app,
        '/notes/emargements/export-$extension',
        'fiche_emargement_${_typeFiche}_${suffixe}_session$_session.$extension',
        mime,
        parametres: _parametres(),
      );
    } finally {
      if (mounted) setState(() => _exportEnCours = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = context.watch<AppState>();
    final annees = _annees(app);
    final semestres = _semestresPourAnnee(app);
    final filieres = _filieresPourSemestre(app);
    final niveaux = _niveauxPourFiliere(app);

    return SingleChildScrollView(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          EntetePage(
            titre: 'Fiche Emargement',
            sousTitre:
                'Liste des étudiants à émarger (devoir ou examen), exportable en CSV et PDF.',
          ),
          const SizedBox(height: 20),
          CarteSection(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Wrap(
                  spacing: 18,
                  runSpacing: 14,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    SizedBox(
                      width: 210,
                      child: DropdownButtonFormField<String>(
                        key: ValueKey<String>(_annee),
                        initialValue: annees.contains(_annee) ? _annee : null,
                        isExpanded: true,
                        decoration: const InputDecoration(
                          labelText: 'Année universitaire',
                          isDense: true,
                        ),
                        items: [
                          const DropdownMenuItem<String>(
                            value: '',
                            child: Text('Toutes les années'),
                          ),
                          for (final annee in annees)
                            DropdownMenuItem<String>(
                              value: annee,
                              child: Text(annee),
                            ),
                        ],
                        onChanged: (valeur) => _changerFiltre(() {
                          _annee = valeur ?? '';
                        }, reinitialiserSemestre: true),
                      ),
                    ),
                    SizedBox(
                      width: 230,
                      child: DropdownButtonFormField<int?>(
                        key: ValueKey<int?>(_semestreId),
                        initialValue: semestres.any((s) => s['id'] == _semestreId)
                            ? _semestreId
                            : null,
                        isExpanded: true,
                        decoration: const InputDecoration(
                          labelText: 'Semestre',
                          isDense: true,
                        ),
                        items: [
                          const DropdownMenuItem<int?>(
                            value: null,
                            child: Text('Tous les semestres'),
                          ),
                          for (final semestre in semestres)
                            DropdownMenuItem<int?>(
                              value: semestre['id'] as int,
                              child: Text(
                                '${semestre['nom']} — ${semestre['annee']}',
                                overflow: TextOverflow.ellipsis,
                                style: const TextStyle(fontSize: 13),
                              ),
                            ),
                        ],
                        onChanged: (valeur) => _changerFiltre(() {
                          _semestreId = valeur;
                        }, reinitialiserFiliere: true),
                      ),
                    ),
                    SizedBox(
                      width: 230,
                      child: DropdownButtonFormField<int?>(
                        key: ValueKey<int?>(_filiereId),
                        initialValue: filieres.any((f) => f['id'] == _filiereId)
                            ? _filiereId
                            : null,
                        isExpanded: true,
                        decoration: const InputDecoration(
                          labelText: 'Filière',
                          isDense: true,
                        ),
                        items: [
                          const DropdownMenuItem<int?>(
                            value: null,
                            child: Text('Toutes les filières'),
                          ),
                          for (final filiere in filieres)
                            DropdownMenuItem<int?>(
                              value: filiere['id'] as int,
                              child: Text(
                                '${filiere['code']} — ${filiere['nom']}',
                                overflow: TextOverflow.ellipsis,
                                style: const TextStyle(fontSize: 13),
                              ),
                            ),
                        ],
                        onChanged: (valeur) => _changerFiltre(() {
                          _filiereId = valeur;
                        }, reinitialiserNiveau: true),
                      ),
                    ),
                    selecteurNiveau(
                      app,
                      _niveauId,
                      (valeur) => _changerFiltre(() => _niveauId = valeur),
                      tous: true,
                      niveaux: niveaux,
                    ),
                    SizedBox(
                      width: 280,
                      child: DropdownButtonFormField<int?>(
                        key: ValueKey<int?>(_ecueId),
                        initialValue:
                            _ecues.any((e) => e['id'] == _ecueId) ? _ecueId : null,
                        isExpanded: true,
                        decoration: InputDecoration(
                          labelText: _chargementEcues
                              ? 'ECUE (chargement...)'
                              : 'ECUE',
                          isDense: true,
                        ),
                        items: [
                          const DropdownMenuItem<int?>(
                            value: null,
                            child: Text('Tous les ECUE'),
                          ),
                          for (final ecue in _ecues)
                            DropdownMenuItem<int?>(
                              value: ecue['id'] as int,
                              child: Text(
                                '${ecue['code']} — ${ecue['nom']}',
                                overflow: TextOverflow.ellipsis,
                                style: const TextStyle(fontSize: 13),
                              ),
                            ),
                        ],
                        onChanged: (valeur) =>
                            setState(() => _ecueId = valeur),
                      ),
                    ),
                    selecteurSession(_session, (valeur) {
                      setState(() => _session = valeur ?? 1);
                    }),
                    SizedBox(
                      width: 180,
                      child: DropdownButtonFormField<String>(
                        initialValue: _typeFiche,
                        isExpanded: true,
                        decoration: const InputDecoration(
                          labelText: 'Type de fiche',
                          isDense: true,
                        ),
                        items: const [
                          DropdownMenuItem(
                            value: 'examen',
                            child: Text('Examen'),
                          ),
                          DropdownMenuItem(
                            value: 'devoir',
                            child: Text('Devoir'),
                          ),
                        ],
                        onChanged: (valeur) => setState(() {
                          _typeFiche = valeur ?? 'examen';
                        }),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 18),
                Wrap(
                  spacing: 12,
                  runSpacing: 10,
                  children: [
                    FilledButton.icon(
                      onPressed: _exportEnCours ? null : () => _exporter('csv'),
                      icon: const Icon(Icons.file_download_outlined, size: 18),
                      label: const Text('Exporter en CSV'),
                    ),
                    OutlinedButton.icon(
                      onPressed: _exportEnCours ? null : () => _exporter('pdf'),
                      icon: const Icon(Icons.picture_as_pdf_outlined, size: 18),
                      label: const Text('Exporter en PDF'),
                    ),
                    if (_exportEnCours)
                      const SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      ),
                  ],
                ),
              ],
            ),
          ),
          const SizedBox(height: 18),
          CarteSection(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'Colonnes exportées',
                  style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
                ),
                const SizedBox(height: 10),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: const [
                    Pastille('Matricule'),
                    Pastille('Prénom'),
                    Pastille('Nom'),
                    Pastille('Date de Naissance'),
                    Pastille('Lieu de Naissance'),
                    Pastille('Emargement'),
                  ],
                ),
                const SizedBox(height: 14),
                Text(
                  'Une fiche est imprimée pour l’ECUE sélectionné, ou pour '
                  'tous les ECUE. L’en-tête du PDF est identique pour la '
                  'session 1 et la session 2 : '
                  'logo CIAR, Centre d’Intelligence Artificielle et de Robotique '
                  'du Mali (CIAR-Mali), Département de la Formation.',
                  style: TextStyle(
                    color: AppCouleurs.texteDoux,
                    fontSize: 12.5,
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
