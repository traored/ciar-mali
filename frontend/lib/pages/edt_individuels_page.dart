import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../state/app_state.dart';
import '../state/semestres_parite.dart';
import '../theme.dart';
import '../widgets/ui.dart';

/// Espace « Emploi du temps individuels ».
///
/// Par défaut (administrateur / gestionnaire), la page liste tous les
/// enseignants. Avec [uniquementMoi], elle est réservée à l'enseignant
/// connecté : seul son emploi du temps est chargé et affiché.
///
/// Dans chaque créneau, l'ECUE et son volume sont affichés en premier, puis
/// le niveau/filière et le groupe. Le volume correspond aux heures *effectuées*
/// ou aux heures *planifiées* (séances × 2 h) selon la bascule choisie.
class EdtIndividuelsPage extends StatefulWidget {
  const EdtIndividuelsPage({super.key, this.uniquementMoi = false});

  /// Limite strictement le périmètre à l'enseignant connecté.
  final bool uniquementMoi;

  @override
  State<EdtIndividuelsPage> createState() => _EdtIndividuelsPageState();
}

class _EdtIndividuelsPageState extends State<EdtIndividuelsPage> {
  static const _jours = [
    'Lundi',
    'Mardi',
    'Mercredi',
    'Jeudi',
    'Vendredi',
    'Samedi',
  ];
  static const _typesEmploi = ['effectuees', 'planifiees'];

  Map<String, dynamic>? _donnees;
  Map<String, dynamic>? _detail;
  int? _detailId;
  bool _chargement = true;
  bool _detailChargement = false;
  String? _erreur;
  String? _detailErreur;
  bool _initialise = false;
  String? _anneeChargee;
  String? _periodeChargee;
  String _typeEmploi = 'effectuees';
  String _recherche = '';
  bool _exportEnCours = false;

  final ScrollController _defilementTableau = ScrollController();
  final ScrollController _defilementGrille = ScrollController();

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final app = context.read<AppState>();
    final annee = app.anneeFiltre;
    final periode = app.periodeFiltre;
    if (!_initialise || annee != _anneeChargee || periode != _periodeChargee) {
      _initialise = true;
      // Un changement de filtre rend la grille ouverte obsolète.
      _detailId = null;
      _detail = null;
      _detailErreur = null;
      _charger();
    }
  }

  @override
  void dispose() {
    _defilementTableau.dispose();
    _defilementGrille.dispose();
    super.dispose();
  }

  Map<String, dynamic> _parametres({
    required String annee,
    required String periode,
    int? enseignantId,
  }) {
    final parametres = <String, dynamic>{'annee': annee};
    final numero = numeroPeriode(periode);
    if (numero == null) {
      parametres['periode'] = periode;
    } else {
      parametres['semestre_numero'] = numero;
    }
    if (!widget.uniquementMoi && enseignantId != null) {
      parametres['enseignant_id'] = enseignantId;
    }
    parametres['type'] = _typeEmploi;
    return parametres;
  }

  String _libelleType() {
    return _typeEmploi == 'planifiees'
        ? 'heures planifiées (séances × 2 h)'
        : 'heures effectuées';
  }

  Future<void> _changerType(String valeur) async {
    if (valeur == _typeEmploi) return;
    setState(() {
      _typeEmploi = valeur;
      _detailId = null;
      _detail = null;
      _detailErreur = null;
    });
    await _charger();
  }

  String _libellePeriode() {
    final periode = _periodeChargee ?? 'impairs';
    final annee = _anneeChargee ?? context.read<AppState>().anneeCourante;
    return libellePeriodeComplete(periode, annee);
  }

  /// Bornes du semestre (ou de la période) renvoyées par l'API.
  String _libelleDates() {
    final dates = _donnees?['dates'] ?? _detail?['dates'];
    if (dates is Map) return '${dates['libelle'] ?? ''}';
    return '';
  }

  String _suffixe(String periode) {
    final numero = numeroPeriode(periode);
    return numero == null ? periode : 'semestre_$numero';
  }

  /// 12.0 → « 12 », 12.5 → « 12,5 » ; utilisé dans les cellules `(12h)`.
  String _formatHeures(dynamic valeur) {
    final nombre = (valeur as num?)?.toDouble() ?? 0;
    if (nombre == nombre.roundToDouble()) return nombre.toInt().toString();
    return nombre.toStringAsFixed(1).replaceAll('.', ',');
  }

  Future<void> _charger({int? enseignantId}) async {
    final app = context.read<AppState>();
    final annee = app.anneeFiltre;
    final periode = app.periodeFiltre;
    _anneeChargee = annee;
    _periodeChargee = periode;
    final estDetail = enseignantId != null;

    if (estDetail) {
      setState(() {
        _detailChargement = true;
        _detailErreur = null;
      });
    } else {
      setState(() {
        _chargement = true;
        _erreur = null;
        _donnees = null;
      });
    }

    try {
      final donnees = await app.api.get(
        widget.uniquementMoi ? '/edt-individuels/moi' : '/edt-individuels',
        _parametres(annee: annee, periode: periode, enseignantId: enseignantId),
      );
      if (!mounted) return;
      final rapport = Map<String, dynamic>.from(donnees as Map);
      if (estDetail) {
        setState(() => _detail = rapport);
      } else {
        setState(() {
          _donnees = rapport;
          if (widget.uniquementMoi) {
            // L'enseignant connecté n'a qu'un rapport : on l'ouvre
            // directement, sans liste ni recherche.
            final liste = (rapport['enseignants'] as List?) ?? [];
            _detail = rapport;
            _detailId = liste.isEmpty
                ? null
                : (liste.first as Map)['id'] as int?;
          }
        });
      }
    } catch (e) {
      if (!mounted) return;
      if (estDetail) {
        setState(() => _detailErreur = e.toString());
      } else {
        setState(() => _erreur = e.toString());
      }
    } finally {
      if (mounted) {
        setState(() {
          if (estDetail) {
            _detailChargement = false;
          } else {
            _chargement = false;
          }
        });
      }
    }
  }

  Future<void> _ouvrirDetail(int id) async {
    setState(() {
      _detailId = id;
      _detail = null;
    });
    await _charger(enseignantId: id);
  }

  void _fermerDetail() {
    setState(() {
      _detailId = null;
      _detail = null;
      _detailErreur = null;
    });
  }

  Future<void> _exporter({int? enseignantId}) async {
    final app = context.read<AppState>();
    final annee = _anneeChargee ?? app.anneeFiltre;
    final periode = _periodeChargee ?? app.periodeFiltre;
    setState(() => _exportEnCours = true);
    try {
      final octets = await app.api.octets(
        widget.uniquementMoi
            ? '/export/emplois-du-temps-individuels/moi'
            : '/export/emplois-du-temps-individuels',
        _parametres(
          annee: annee,
          periode: periode,
          enseignantId: enseignantId,
        ),
      );
      final prefix = widget.uniquementMoi
          ? 'edt_individuel_moi'
          : enseignantId == null
              ? 'edt_individuels'
              : 'edt_individuel_${enseignantId}';
      telechargerOctets(
        octets,
        '${prefix}_${annee}_${_suffixe(periode)}.pdf',
        'application/pdf',
      );
      if (mounted) afficherMessage(context, 'PDF téléchargé');
    } catch (e) {
      if (mounted) afficherMessage(context, e.toString(), erreur: true);
    } finally {
      if (mounted) setState(() => _exportEnCours = false);
    }
  }

  List<Map<String, dynamic>> _tousLesEnseignants() {
    final liste = (_donnees?['enseignants'] as List?) ?? [];
    return liste
        .map((e) => Map<String, dynamic>.from(e as Map))
        .toList();
  }

  List<Map<String, dynamic>> get _enseignants {
    final cible = _recherche.trim().toLowerCase();
    if (cible.isEmpty) return _tousLesEnseignants();
    return _tousLesEnseignants().where((enseignant) {
      return [
        enseignant['matricule'],
        enseignant['prenom'],
        enseignant['nom'],
        enseignant['date_naissance'],
        enseignant['lieu_naissance'],
      ].join(' ').toLowerCase().contains(cible);
    }).toList();
  }

  Map<String, dynamic>? _enseignantParId(int id) {
    for (final enseignant in _tousLesEnseignants()) {
      if (enseignant['id'] == id) return enseignant;
    }
    return null;
  }

  @override
  Widget build(BuildContext context) {
    final app = context.watch<AppState>();
    return SingleChildScrollView(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          EntetePage(
            titre: 'Emploi du temps individuels',
            sousTitre: widget.uniquementMoi
                ? 'Votre emploi du temps en ${_libelleType()} — '
                    '${_libellePeriode()}${_libelleDates().isEmpty ? '' : ' (${_libelleDates()})'}.'
                : 'Volumes en ${_libelleType()} par ECUE, niveau/filière et groupe — '
                    '${_libellePeriode()}${_libelleDates().isEmpty ? '' : ' (${_libelleDates()})'}.',
            actions: [
              OutlinedButton.icon(
                onPressed: _chargement || _exportEnCours ? null : () => _charger(),
                icon: const Icon(Icons.refresh, size: 18),
                label: const Text('Actualiser'),
              ),
              ElevatedButton.icon(
                onPressed: _exportEnCours ? null : () => _exporter(),
                icon: const Icon(Icons.picture_as_pdf_outlined, size: 18),
                label: Text(widget.uniquementMoi ? 'Exporter mon EDT' : 'Exporter tous'),
              ),
            ],
          ),
          const SizedBox(height: 16),
          Wrap(
            spacing: 12,
            runSpacing: 12,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              _selecteurType(),
              Text(
                _typeEmploi == 'planifiees'
                    ? 'Chaque séance programmée compte 2 h.'
                    : 'Seules les séances marquées « effectuée » comptent.',
                style: const TextStyle(fontSize: 12, color: AppCouleurs.texteDoux),
              ),
            ],
          ),
          const SizedBox(height: 16),
          if (_chargement)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 90),
              child: Center(child: CircularProgressIndicator()),
            )
          else if (_erreur != null)
            CarteSection(
              child: EtatVide(
                message: _erreur!,
                icone: Icons.cloud_off_outlined,
                action: ElevatedButton(
                  onPressed: () => _charger(),
                  child: const Text('Réessayer'),
                ),
              ),
            )
          else if (_donnees == null)
            const CarteSection(
              child: EtatVide(
                message: 'Aucun emploi du temps individuel disponible.',
                icone: Icons.event_busy_outlined,
              ),
            )
          else
            _contenu(app),
        ],
      ),
    );
  }

  Widget _contenu(AppState app) {
    if (widget.uniquementMoi) {
      if (_detailId == null) {
        return const CarteSection(
          child: EtatVide(
            message: 'Aucun emploi du temps individuel disponible pour votre compte.',
            icone: Icons.event_busy_outlined,
          ),
        );
      }
      return _carteDetail();
    }
    final totaux = Map<String, dynamic>.from((_donnees!['totaux'] as Map?) ?? {});
    final total = (totaux['heures'] as num?)?.toDouble() ?? 0;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Wrap(
          spacing: 14,
          runSpacing: 14,
          children: [
            SizedBox(
              width: 240,
              child: CarteIndicateur(
                libelle: 'Enseignants',
                valeur: '${totaux['enseignants'] ?? _enseignants.length}',
                detail: _libellePeriode(),
                icone: Icons.badge_outlined,
              ),
            ),
            SizedBox(
              width: 240,
              child: CarteIndicateur(
                libelle: _typeEmploi == 'planifiees'
                    ? 'Heures planifiées'
                    : 'Heures effectuées',
                valeur: '${_formatHeures(total)} h',
                detail: _typeEmploi == 'planifiees'
                    ? 'Séances programmées × 2 h'
                    : 'Séances marquées « effectuée »',
                icone: Icons.task_alt_outlined,
                couleur: AppCouleurs.vert,
              ),
            ),
          ],
        ),
        const SizedBox(height: 18),
        CarteSection(
          titre: 'Liste des enseignants',
          sousTitre:
              'Cliquez sur 👁 pour afficher l’emploi du temps individuel.',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Wrap(
                spacing: 12,
                runSpacing: 12,
                crossAxisAlignment: WrapCrossAlignment.end,
                children: [
                  _filtre(
                    'Recherche',
                    SizedBox(
                      width: 280,
                      child: TextField(
                        onChanged: (v) => setState(() => _recherche = v),
                        decoration: const InputDecoration(
                          hintText: 'Matricule, prénom, nom, naissance…',
                          prefixIcon: Icon(Icons.search, size: 20),
                          isDense: true,
                        ),
                      ),
                    ),
                  ),
                  _filtre(
                    'Année universitaire',
                    SizedBox(
                      width: 170,
                      child: DropdownButtonFormField<String>(
                        key: ValueKey('annee-${app.anneeFiltre}'),
                        initialValue: app.anneeFiltre,
                        isExpanded: true,
                        decoration: const InputDecoration(isDense: true),
                        items: [
                          for (final annee in app.anneesFiltre)
                            DropdownMenuItem(
                              value: annee,
                              child: Text(annee),
                            ),
                        ],
                        onChanged: (v) {
                          if (v != null) app.definirFiltres(annee: v);
                        },
                      ),
                    ),
                  ),
                  _filtre(
                    'Semestre',
                    SizedBox(
                      width: 230,
                      child: DropdownButtonFormField<String>(
                        key: ValueKey('periode-${app.periodeFiltre}'),
                        initialValue: app.periodeFiltre,
                        isExpanded: true,
                        decoration: const InputDecoration(isDense: true),
                        items: [
                          for (final periode in periodesFiltre)
                            DropdownMenuItem(
                              value: periode,
                              child: Text(
                                libellePeriodeFiltre(periode),
                                overflow: TextOverflow.ellipsis,
                              ),
                            ),
                        ],
                        onChanged: (v) {
                          if (v != null) app.definirFiltres(periode: v);
                        },
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              if (_enseignants.isEmpty)
                const EtatVide(
                  message: 'Aucun enseignant ne correspond à la recherche.',
                  icone: Icons.person_off_outlined,
                )
              else
                Scrollbar(
                  controller: _defilementTableau,
                  thumbVisibility: true,
                  scrollbarOrientation: ScrollbarOrientation.bottom,
                  child: SingleChildScrollView(
                    controller: _defilementTableau,
                    scrollDirection: Axis.horizontal,
                    child: DataTable(
                      columnSpacing: 18,
                      horizontalMargin: 4,
                      showCheckboxColumn: false,
                      columns: const [
                        DataColumn(label: Text('MATRICULE')),
                        DataColumn(label: Text('PRÉNOM')),
                        DataColumn(label: Text('NOM')),
                        DataColumn(label: Text('DATE ET LIEU DE NAISSANCE')),
                        DataColumn(label: Text('ACTION')),
                      ],
                      rows: [
                        for (final enseignant in _enseignants)
                          DataRow(cells: [
                            DataCell(
                              Text(
                                '${enseignant['matricule'] ?? ''}',
                                style: const TextStyle(fontSize: 12),
                              ),
                            ),
                            DataCell(
                              Text(
                                '${enseignant['prenom'] ?? ''}',
                                style: const TextStyle(fontSize: 12),
                              ),
                            ),
                            DataCell(
                              Text(
                                '${enseignant['nom'] ?? ''}',
                                style: const TextStyle(fontSize: 12),
                              ),
                            ),
                            DataCell(
                              Text(
                                [
                                  formaterDate(
                                      '${enseignant['date_naissance'] ?? ''}'),
                                  '${enseignant['lieu_naissance'] ?? ''}',
                                ].where((v) => v.isNotEmpty && v != '—').join(' · '),
                                style: const TextStyle(fontSize: 12),
                              ),
                            ),
                            DataCell(
                              IconButton(
                                tooltip: 'Voir EDT individuel',
                                icon: const Icon(
                                  Icons.visibility_outlined,
                                  color: AppCouleurs.bleu,
                                  size: 20,
                                ),
                                onPressed: () =>
                                    _ouvrirDetail(enseignant['id'] as int),
                              ),
                            ),
                          ]),
                      ],
                    ),
                  ),
                ),
            ],
          ),
        ),
        if (_detailId != null) ...[
          const SizedBox(height: 18),
          _carteDetail(),
        ],
      ],
    );
  }

  Widget _carteDetail() {
    final enseignant = _detailId == null ? null : _enseignantParId(_detailId!);
    final nom = [
      '${enseignant?['prenom'] ?? ''}',
      '${enseignant?['nom'] ?? ''}',
    ].join(' ').trim();
    final total = ((enseignant?['heures'] as num?)?.toDouble() ?? 0);
    final motTotal = _typeEmploi == 'planifiees' ? 'planifiées' : 'effectuées';
    final dates = _libelleDates();
    // Les heures supplémentaires ne s'affichent que sur une période
    // impairs/pairs, jamais sur un numéro de semestre précis.
    final afficherSupplementaires =
        (_donnees?['afficher_heures_supplementaires'] ??
            _detail?['afficher_heures_supplementaires']) ==
        true;
    final supplementaires =
        (enseignant?['heures_supplementaires'] as num?)?.toDouble() ?? 0;
    return CarteSection(
      titre: 'Emploi du temps individuel — $nom',
      sousTitre:
          '${_formatHeures(total)} h $motTotal · ${_libellePeriode()}'
          '${dates.isEmpty ? '' : ' ($dates)'}'
          '${afficherSupplementaires ? ' · Total Heures supplémentaires : ${_formatHeures(supplementaires)} h' : ''}',
      action: Wrap(
        spacing: 8,
        children: [
          OutlinedButton.icon(
            onPressed: _exportEnCours || _detail == null
                ? null
                : () => _exporter(enseignantId: _detailId),
            icon: const Icon(Icons.picture_as_pdf_outlined, size: 16),
            label: const Text('Exporter cet EDT'),
          ),
          if (!widget.uniquementMoi)
            IconButton(
              tooltip: 'Fermer',
              icon: const Icon(Icons.close),
              onPressed: _fermerDetail,
            ),
        ],
      ),
      child: _corpsDetail(),
    );
  }

  Widget _corpsDetail() {
    if (_detailChargement && _detail == null) {
      return const Padding(
        padding: EdgeInsets.symmetric(vertical: 60),
        child: Center(child: CircularProgressIndicator()),
      );
    }
    if (_detailErreur != null) {
      return EtatVide(
        message: _detailErreur!,
        icone: Icons.cloud_off_outlined,
        action: ElevatedButton(
          onPressed: () => _charger(enseignantId: _detailId),
          child: const Text('Réessayer'),
        ),
      );
    }
    if (_detail == null) {
      return const EtatVide(
        message: 'Aucun emploi du temps pour cet enseignant.',
        icone: Icons.event_busy_outlined,
      );
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          'Créneaux 8h – 17h · Lundi au Samedi',
          style: const TextStyle(
            fontSize: 12.5,
            color: AppCouleurs.texteDoux,
          ),
        ),
        const SizedBox(height: 10),
        _grille(_detail!),
      ],
    );
  }

  List<String> _textesCellule(Map<String, dynamic>? cellule) {
    if (cellule == null) return const [];
    final lignes = (cellule['lignes'] as List?) ?? [];
    return lignes.map((e) {
      final ligne = Map<String, dynamic>.from(e as Map);
      final contexte = [
        '${ligne['niveau'] ?? ''}',
        '${ligne['groupe'] ?? ''}',
      ].where((v) => v.isNotEmpty).join(' · ');
      final intitule = [
        '${ligne['code'] ?? ''}',
        '${ligne['nom'] ?? ''}',
      ].where((v) => v.isNotEmpty).join(' ');
      final valeur = '$intitule (${_formatHeures(ligne['heures'])}h)';
      return contexte.isEmpty ? valeur : '$valeur\n$contexte';
    }).toList();
  }

  Widget _grille(Map<String, dynamic> rapport) {
    final creneauxBruts = (rapport['creneaux'] as List?) ?? [];
    final creneaux = creneauxBruts
        .map((c) => Map<String, dynamic>.from(c as Map))
        .toList();

    final horaires = <Map<String, dynamic>>[];
    final vus = <String>{};
    for (final creneau in creneaux) {
      final cle = '${creneau['debut']}-${creneau['fin']}';
      if (vus.add(cle)) {
        horaires.add({
          'debut': '${creneau['debut']}',
          'fin': '${creneau['fin']}',
        });
      }
    }
    if (horaires.isEmpty) {
      horaires.add({'debut': '08:00', 'fin': '10:00'});
    }
    horaires.sort((a, b) => '${a['debut']}'.compareTo('${b['debut']}'));

    final indexHoraire = <String, int>{};
    for (var i = 0; i < horaires.length; i++) {
      indexHoraire['${horaires[i]['debut']}-${horaires[i]['fin']}'] = i;
    }
    final idParJourHoraire = <String, int>{};
    for (final creneau in creneaux) {
      final index = indexHoraire['${creneau['debut']}-${creneau['fin']}'];
      if (index != null) {
        idParJourHoraire['${creneau['jour']}-$index'] = creneau['id'] as int;
      }
    }

    final enseignants = (rapport['enseignants'] as List?) ?? [];
    final detail = enseignants.isEmpty
        ? <String, dynamic>{}
        : Map<String, dynamic>.from(enseignants.first as Map);
    final cellules = <String, Map<String, dynamic>>{};
    for (final brut in ((detail['cellules'] as List?) ?? [])) {
      final cellule = Map<String, dynamic>.from(brut as Map);
      cellules['${cellule['jour']}-${cellule['creneau_id']}'] = cellule;
    }

    return Scrollbar(
      controller: _defilementGrille,
      thumbVisibility: true,
      scrollbarOrientation: ScrollbarOrientation.bottom,
      child: SingleChildScrollView(
        controller: _defilementGrille,
        scrollDirection: Axis.horizontal,
        child: Table(
          columnWidths: const {0: FixedColumnWidth(110)},
          defaultColumnWidth: const FixedColumnWidth(210),
          border: TableBorder.all(color: AppCouleurs.bordure),
          children: [
            TableRow(
              children: [
                _celluleEntete('CRÉNEAU'),
                for (final jour in _jours) _celluleEntete(jour),
              ],
            ),
            for (var index = 0; index < horaires.length; index++)
              TableRow(
                children: [
                  _celluleHoraire(
                    '${horaires[index]['debut']}\n${horaires[index]['fin']}',
                  ),
                  for (var jour = 0; jour < _jours.length; jour++)
                    _celluleDuJour(jour, index, idParJourHoraire, cellules),
                ],
              ),
          ],
        ),
      ),
    );
  }

  Widget _celluleDuJour(
    int jour,
    int indexHoraire,
    Map<String, int> idParJourHoraire,
    Map<String, Map<String, dynamic>> cellules,
  ) {
    final identifiant = idParJourHoraire['$jour-$indexHoraire'];
    final cle = identifiant == null ? '' : '$jour-$identifiant';
    return _celluleContenu(_textesCellule(cellules[cle]));
  }

  Widget _celluleEntete(String texte) {
    return Container(
      color: AppCouleurs.bleu,
      padding: const EdgeInsets.symmetric(vertical: 11),
      child: Center(
        child: Text(
          texte,
          textAlign: TextAlign.center,
          style: const TextStyle(
            color: Colors.white,
            fontSize: 11.5,
            fontWeight: FontWeight.w700,
          ),
        ),
      ),
    );
  }

  Widget _celluleHoraire(String texte) {
    return Container(
      color: const Color(0xFFF1F5F9),
      constraints: const BoxConstraints(minHeight: 74),
      padding: const EdgeInsets.all(8),
      child: Center(
        child: Text(
          texte,
          textAlign: TextAlign.center,
          style: const TextStyle(
            fontSize: 11,
            fontWeight: FontWeight.w700,
            color: AppCouleurs.texteDoux,
          ),
        ),
      ),
    );
  }

  Widget _celluleContenu(List<String> textes) {
    return Container(
      constraints: const BoxConstraints(minHeight: 88),
      padding: const EdgeInsets.all(9),
      color: textes.isEmpty ? Colors.white : const Color(0xFFF8FAFC),
      child: textes.isEmpty
          ? const Center(
              child: Text(
                '—',
                style: TextStyle(color: Color(0xFF94A3B8)),
              ),
            )
          : Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                for (final texte in textes)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 5),
                    child: Text(
                      texte,
                      style: const TextStyle(fontSize: 12.5, height: 1.3),
                    ),
                  ),
              ],
            ),
    );
  }

  Widget _selecteurType() {
    return Container(
      padding: const EdgeInsets.all(4),
      decoration: BoxDecoration(
        color: AppCouleurs.carte,
        borderRadius: BorderRadius.circular(11),
        border: Border.all(color: AppCouleurs.bordure),
      ),
      child: ToggleButtons(
        isSelected: [for (final type in _typesEmploi) type == _typeEmploi],
        onPressed: (index) => _changerType(_typesEmploi[index]),
        constraints: const BoxConstraints(minHeight: 38, minWidth: 190),
        borderColor: AppCouleurs.bordure,
        selectedBorderColor: AppCouleurs.bleu,
        fillColor: AppCouleurs.bleu,
        selectedColor: Colors.white,
        color: AppCouleurs.texteDoux,
        borderRadius: BorderRadius.circular(8),
        children: const [
          Padding(
            padding: EdgeInsets.symmetric(horizontal: 14),
            child: Text('Heures effectuées'),
          ),
          Padding(
            padding: EdgeInsets.symmetric(horizontal: 14),
            child: Text('Heures planifiées'),
          ),
        ],
      ),
    );
  }

  Widget _filtre(String label, Widget enfant) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          label,
          style: const TextStyle(
            fontSize: 10.5,
            fontWeight: FontWeight.w700,
            color: AppCouleurs.texteDoux,
          ),
        ),
        const SizedBox(height: 5),
        enfant,
      ],
    );
  }
}
