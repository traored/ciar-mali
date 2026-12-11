import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../state/app_state.dart';
import '../state/semestres_parite.dart'
    show libellePeriodeFiltre, periodeDeSemestre;
import '../theme.dart';
import '../widgets/ui.dart';
import 'notes/commun.dart';

/// Identifiants des niveaux rattachÃ©s Ã  [semestreId].
///
/// Les UE portent la relation la plus fiable. Le nom du semestre (Â« Master 1 -
/// Semestre 1 Â», Â« IngÃ©nieur 5 - Semestre 2 Â») sert de repli pour les niveaux
/// sans UE, comme dans la recherche du semestre courant d'un niveau.
List<int> _idsNiveauxDuSemestre(AppState app, int semestreId) {
  final ids = <int>{};
  for (final ue in app.ues) {
    if (ue['semestre_id'] != semestreId) continue;
    final principal = ue['niveau_id'];
    if (principal is int) ids.add(principal);
    final supplementaires = ue['niveau_ids'];
    if (supplementaires is List) {
      for (final id in supplementaires) {
        if (id is int) ids.add(id);
      }
    }
  }

  Map<String, dynamic>? semestre;
  for (final liste in [app.semestres, app.semestresTous]) {
    for (final candidat in liste) {
      if (candidat['id'] == semestreId) {
        semestre = candidat;
        break;
      }
    }
    if (semestre != null) break;
  }
  final nomSemestre = '${semestre?['nom'] ?? ''}'.toLowerCase();
  if (nomSemestre.isNotEmpty) {
    for (final liste in [app.niveaux, app.niveauxTous]) {
      for (final niveau in liste) {
        final id = niveau['id'];
        final nom = '${niveau['nom'] ?? ''}'.trim().toLowerCase();
        if (id is! int || nom.isEmpty) continue;
        final motif = RegExp(
          '(^|[^0-9a-z])${RegExp.escape(nom)}(?![0-9])',
        );
        if (motif.hasMatch(nomSemestre)) ids.add(id);
      }
    }
  }
  return ids.toList();
}

/// Niveau Ã  afficher quand on ouvre [semestreId].
///
/// Le niveau dÃ©jÃ  choisi est conservÃ© lorsqu'il appartient au semestre ; sinon
/// on prend le premier niveau du rÃ©fÃ©rentiel (tri filiÃ¨re/ordre), ce qui donne
/// une sÃ©lection stable et cohÃ©rente avec le sÃ©lecteur de niveau.
int? _niveauParDefautDuSemestre(
  AppState app,
  int? semestreId, {
  int? actuel,
}) {
  if (semestreId == null) return null;
  final ids = _idsNiveauxDuSemestre(app, semestreId).toSet();
  if (ids.isEmpty) return null;
  if (actuel != null && ids.contains(actuel)) return actuel;
  for (final liste in [app.niveaux, app.niveauxTous]) {
    for (final niveau in liste) {
      final id = niveau['id'];
      if (id is int && ids.contains(id)) return id;
    }
  }
  final restants = ids.toList()..sort();
  return restants.isEmpty ? null : restants.first;
}

/// Niveau dÃ©duit de la rÃ©ponse serveur si les UE ne sont pas encore chargÃ©es.
int? _niveauDepuisReponse(AppState app, Map<String, dynamic>? donnees) {
  final semestre = donnees?['semestre'];
  final niveaux = semestre is Map ? semestre['niveaux'] : null;
  if (niveaux is! List) return null;
  for (final nomServeur in niveaux) {
    final nom = '$nomServeur'.trim();
    if (nom.isEmpty) continue;
    for (final liste in [app.niveaux, app.niveauxTous]) {
      for (final niveau in liste) {
        final id = niveau['id'];
        if (id is int && '${niveau['nom'] ?? ''}'.trim() == nom) return id;
      }
    }
  }
  return null;
}

/// Niveaux du semestre affichÃ©, avec le nom court attendu dans les titres.
String _libelleNiveaux(
  AppState app,
  Map<String, dynamic>? donnees, [
  int? niveauId,
]) {
  if (niveauId != null) {
    for (final liste in [app.niveaux, app.niveauxTous]) {
      for (final niveau in liste) {
        if (niveau['id'] == niveauId) return '${niveau['nom'] ?? ''}';
      }
    }
  }

  final semestre = donnees?['semestre'];
  if (semestre is Map) {
    final niveaux = semestre['niveaux'];
    if (niveaux is List && niveaux.isNotEmpty) {
      return niveaux.map((niveau) => '$niveau').join(', ');
    }
  }

  final ids = <int>{};
  for (final ue in app.ues) {
    if (ue['semestre_id'] != app.semestreId) continue;
    final principal = ue['niveau_id'];
    if (principal is int) ids.add(principal);
    final supplementaires = ue['niveau_ids'];
    if (supplementaires is List) {
      for (final id in supplementaires) {
        if (id is int) ids.add(id);
      }
    }
  }
  final noms = <String>[];
  for (final id in ids) {
    final niveau = app.niveaux.firstWhere(
      (element) => element['id'] == id,
      orElse: () => const {},
    );
    final nom = '${niveau['nom'] ?? ''}';
    if (nom.isNotEmpty && !noms.contains(nom)) noms.add(nom);
  }
  noms.sort();
  return noms.join(', ');
}

/// Semestre affichÃ© : rÃ©ponse du serveur (paritÃ© incluse) ou rÃ©fÃ©rentiel local.
Map<String, dynamic>? _semestreAffiche(
  AppState app,
  Map<String, dynamic>? donnees,
) {
  final reponse = donnees?['semestre'];
  if (reponse is Map && reponse.isNotEmpty) {
    return Map<String, dynamic>.from(reponse);
  }
  for (final liste in [app.semestres, app.semestresTous]) {
    for (final semestre in liste) {
      if (semestre['id'] == app.semestreId) return semestre;
    }
  }
  return app.semestreSelectionne;
}

class DashboardPage extends StatefulWidget {
  const DashboardPage({super.key});

  @override
  State<DashboardPage> createState() => _DashboardPageState();
}

class _DashboardPageState extends State<DashboardPage> {
  Map<String, dynamic>? _donnees;
  bool _chargement = true;
  String? _erreur;
  bool _generation = false;
  int? _niveauId;
  String? _parite;
  int? _semestreSuivi;
  final ScrollController _controleTable = ScrollController();

  @override
  void initState() {
    super.initState();
    final app = context.read<AppState>();
    _semestreSuivi = app.semestreId;
    _niveauId = _niveauParDefautDuSemestre(app, app.semestreId);
    _charger();
  }

  @override
  void dispose() {
    _controleTable.dispose();
    super.dispose();
  }

  Future<void> _charger() async {
    final app = context.read<AppState>();
    setState(() {
      _chargement = true;
      _erreur = null;
    });
    try {
      final donnees = await app.api.get('/tableau-de-bord', {
        'semestre_id': app.semestreId,
        'semaine': app.semaine,
        if (_niveauId != null) 'niveau_id': _niveauId,
        if (_parite != null) ...{
          'parite': _parite,
          'annee': app.anneeCourante,
        },
      });
      if (mounted) {
        setState(() => _donnees = donnees as Map<String, dynamic>);
        if (_niveauId == null && _parite == null && app.semestreId != null) {
          final candidat = _niveauDepuisReponse(app, _donnees);
          if (candidat != null) {
            setState(() => _niveauId = candidat);
            await _charger();
            return;
          }
        }
      }
    } catch (e) {
      if (mounted) setState(() => _erreur = e.toString());
    } finally {
      if (mounted) setState(() => _chargement = false);
    }
  }

  /// SÃ©lectionne un semestre et aligne le niveau sur un de ses niveaux.
  Future<void> _selectionnerSemestre(
    int id, {
    bool conserverNiveau = false,
  }) async {
    if (!mounted) return;
    final app = context.read<AppState>();
    _semestreSuivi = id;
    final niveau = conserverNiveau
        ? _niveauId
        : _niveauParDefautDuSemestre(app, id, actuel: _niveauId);
    setState(() {
      _parite = null;
      _niveauId = niveau;
    });
    await app.selectionnerSemestre(id);
  }

  /// RÃ©aligne le niveau lorsqu'un semestre change hors de cette page.
  Future<void> _ajusterNiveauAuSemestre(int? semestreId) async {
    if (!mounted || semestreId == null) return;
    final app = context.read<AppState>();
    setState(() {
      _parite = null;
      _niveauId = _niveauParDefautDuSemestre(
        app,
        semestreId,
        actuel: _niveauId,
      );
    });
    await _charger();
  }

  /// Applique le filtre niveau et aligne le semestre sur la pÃ©riode courante.
  ///
  /// Un niveau prÃ©cis ouvre son semestre courant ; Â« Tous les niveaux Â» ouvre
  /// les semestres impairs ou pairs de l'annÃ©e universitaire courante.
  Future<void> _appliquerNiveau(int? niveauId) async {
    if (!mounted) return;
    setState(() => _niveauId = niveauId);
    final app = context.read<AppState>();

    if (niveauId != null) {
      setState(() => _parite = null);
      final cible = app.semestreCourantNiveau(niveauId) ??
          app.semestreIdParPeriode(
            periodeDeSemestre(null),
            annee: app.anneeCourante,
          );
      if (cible != null && cible != app.semestreId) {
        await _selectionnerSemestre(cible, conserverNiveau: true);
      } else {
        _semestreSuivi = app.semestreId;
      }
    } else {
      final periode = periodeDeSemestre(null);
      setState(() => _parite = periode);
      await app.definirFiltres(annee: app.anneeCourante, periode: periode);
      var cible = app.semestreIdParPeriode(periode, annee: app.anneeCourante);
      cible ??= _semestreParPeriode(app, periode, app.anneeCourante);
      if (cible != null && cible != app.semestreId) {
        _semestreSuivi = cible;
        await app.selectionnerSemestre(cible);
      } else {
        _semestreSuivi = app.semestreId;
      }
    }

    if (!mounted) return;
    await _charger();
  }

  int? _semestreParPeriode(AppState app, String periode, String annee) {
    for (final liste in [app.semestresTous, app.semestres]) {
      for (final semestre in liste) {
        if ('${semestre['annee'] ?? ''}' == annee &&
            periodeDeSemestre(semestre) == periode &&
            semestre['id'] is int) {
          return semestre['id'] as int;
        }
      }
    }
    return null;
  }

  Widget _selecteurSemestre(AppState app) {
    final valeur = _parite ?? 'id:${app.semestreId}';
    final source = (app.estAdmin && app.semestresTous.isNotEmpty)
        ? app.semestresTous
        : app.semestres;
    final semestres = List<Map<String, dynamic>>.from(source);
    final courant = _semestreAffiche(app, null);
    if (courant != null && !semestres.any((s) => s['id'] == courant['id'])) {
      semestres.add(courant);
    }

    return SizedBox(
      width: 260,
      child: DropdownButtonFormField<String>(
        key: ValueKey<String>(valeur),
        initialValue: valeur,
        isExpanded: true,
        decoration: const InputDecoration(labelText: 'Semestre', isDense: true),
        items: [
          if (_niveauId == null)
            for (final periode in const ['impairs', 'pairs'])
              DropdownMenuItem<String>(
                value: periode,
                child: Text(
                  '${libellePeriodeFiltre(periode)} Â· ${app.anneeCourante}',
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(fontSize: 13),
                ),
              ),
          for (final semestre in semestres)
            DropdownMenuItem<String>(
              value: 'id:${semestre['id']}',
              child: Text(
                '${semestre['nom']} Â· ${semestre['annee']}',
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(fontSize: 13),
              ),
            ),
        ],
        onChanged: (valeurChoisie) async {
          if (valeurChoisie == null) return;
          if (valeurChoisie == 'impairs' || valeurChoisie == 'pairs') {
            setState(() => _parite = valeurChoisie);
            await app.definirFiltres(
              annee: app.anneeCourante,
              periode: valeurChoisie,
            );
            _semestreSuivi = app.semestreId;
          } else {
            final id = int.tryParse(valeurChoisie.substring(3));
            if (id == null) return;
            await _selectionnerSemestre(id);
          }
          if (!mounted) return;
          await _charger();
        },
      ),
    );
  }

  Future<void> _exporterRapport() async {
    final app = context.read<AppState>();
    await telechargerDepuisApi(
      context,
      app,
      '/export/rapport-activites',
      'rapport_activites_.pdf',
      'application/pdf',
      parametres: {
        'semestre_id': app.semestreId,
        if (_niveauId != null) 'niveau_id': _niveauId,
        if (_parite != null) ...{
          'parite': _parite,
          'annee': app.anneeCourante,
        },
      },
    );
  }

  Future<void> _generer() async {
    final app = context.read<AppState>();
    final ok = await confirmer(
      context,
      titre: 'GÃ©nÃ©rer lâ€™emploi du temps',
      message:
          'Le gÃ©nÃ©rateur va recalculer les sÃ©ances du semestre sÃ©lectionnÃ©. Les sÃ©ances verrouillÃ©es sont conservÃ©es. Continuer ?',
      action: 'GÃ©nÃ©rer',
      danger: false,
    );
    if (!ok || !mounted) return;
    setState(() => _generation = true);
    try {
      final resultat = await app.api.post('/generer', {
        'semestre_id': app.semestreId,
        'remplacer': true,
      });
      await _charger();
      if (!mounted) return;
      await showDialog<void>(
        context: context,
        builder: (context) => AlertDialog(
          title: const Text('GÃ©nÃ©ration terminÃ©e', style: TextStyle(fontWeight: FontWeight.w700)),
          content: SizedBox(
            width: 520,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('${resultat['message']}', style: const TextStyle(fontSize: 13)),
                if ((resultat['non_placees'] as List).isNotEmpty) ...[
                  const SizedBox(height: 14),
                  const Text('Points Ã  vÃ©rifier :', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 12.5)),
                  const SizedBox(height: 8),
                  ConstrainedBox(
                    constraints: const BoxConstraints(maxHeight: 220),
                    child: SingleChildScrollView(
                      child: Column(
                        children: [
                          for (final point in resultat['non_placees'] as List)
                            Padding(
                              padding: const EdgeInsets.only(bottom: 8),
                              child: Row(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  const Icon(Icons.warning_amber_rounded, size: 16, color: AppCouleurs.ambre),
                                  const SizedBox(width: 8),
                                  Expanded(
                                    child: Text(
                                      '${point['ecue']} Â· ${point['groupes']} (${point['type']}) â€” ${point['raison']}',
                                      style: const TextStyle(fontSize: 12),
                                    ),
                                  ),
                                ],
                              ),
                            ),
                        ],
                      ),
                    ),
                  ),
                ],
              ],
            ),
          ),
          actions: [
            ElevatedButton(onPressed: () => Navigator.pop(context), child: const Text('Fermer')),
          ],
        ),
      );
    } catch (e) {
      if (mounted) afficherMessage(context, e.toString(), erreur: true);
    } finally {
      if (mounted) setState(() => _generation = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = context.watch<AppState>();
    if (app.semestreId != _semestreSuivi) {
      _semestreSuivi = app.semestreId;
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted) return;
        _ajusterNiveauAuSemestre(context.read<AppState>().semestreId);
      });
    }
    final semestre = _semestreAffiche(app, _donnees);
    final libelleNiveaux = _libelleNiveaux(app, _donnees, _niveauId);
    return RefreshIndicator(
      onRefresh: _charger,
      child: SingleChildScrollView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            EntetePage(
              titre: 'Tableau de bord',
              sousTitre: semestre == null
                  ? 'Vue dâ€™ensemble de lâ€™activitÃ© acadÃ©mique.'
                  : '${semestre['nom']} Â· ${semestre['annee']} â€” '
                      '${app.libelleSemaine(app.semaine)}'
                      '${libelleNiveaux.isEmpty ? '' : ' Â· $libelleNiveaux'}',
              actions: [
                OutlinedButton.icon(
                  onPressed: _charger,
                  icon: const Icon(Icons.refresh, size: 18),
                  label: const Text('Actualiser'),
                ),
                OutlinedButton.icon(
                  onPressed: _exporterRapport,
                  icon: const Icon(Icons.picture_as_pdf_outlined, size: 18),
                  label: const Text('Rapport d\'activitÃ©s (PDF)'),
                ),
                if (app.peutModifier)
                  ElevatedButton.icon(
                    onPressed: _generation ? null : _generer,
                    icon: _generation
                        ? const SizedBox(
                            width: 16,
                            height: 16,
                            child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                          )
                        : const Icon(Icons.auto_awesome, size: 18),
                    label: Text(_generation ? 'GÃ©nÃ©rationâ€¦' : 'GÃ©nÃ©rer lâ€™emploi du temps'),
                  ),
              ],
            ),
            const SizedBox(height: 20),
            CarteSection(
              titre: 'Filtres',
              child: Wrap(
                spacing: 16,
                runSpacing: 12,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  _selecteurSemestre(app),
                  KeyedSubtree(
                    key: ValueKey<int?>(_niveauId),
                    child: selecteurNiveau(
                      app,
                      _niveauId,
                      (valeur) => _appliquerNiveau(valeur),
                      largeur: 260,
                      tous: app.estAdmin,
                    ),
                  ),
                  if (_niveauId != null)
                    TextButton.icon(
                      onPressed: () => _appliquerNiveau(null),
                      icon: const Icon(Icons.filter_alt_off_outlined, size: 16),
                      label: const Text('Tous les niveaux'),
                    ),
                  Text(
                    _niveauId == null
                        ? 'Toutes les sÃ©ances des semestres ${libellePeriodeFiltre(_parite ?? periodeDeSemestre(null)).toLowerCase()} '
                            '${app.anneeCourante}'
                        : 'Niveau du semestre sÃ©lectionnÃ©',
                    style: const TextStyle(
                      fontSize: 11.5,
                      color: AppCouleurs.texteDoux,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 18),
            if (_chargement)
              const Padding(
                padding: EdgeInsets.symmetric(vertical: 80),
                child: Center(child: CircularProgressIndicator()),
              )
            else if (_erreur != null)
              CarteSection(
                child: EtatVide(
                  message: _erreur!,
                  icone: Icons.cloud_off_outlined,
                  action: ElevatedButton(onPressed: _charger, child: const Text('RÃ©essayer')),
                ),
              )
            else if (_donnees != null)
              _contenu(app, libelleNiveaux),
          ],
        ),
      ),
    );
  }

  Widget _contenu(AppState app, String libelleNiveaux) {
    final indicateurs = _donnees!['indicateurs'] as Map<String, dynamic>;
    final charge = Map<String, dynamic>.from(_donnees!['charge_jours'] as Map);
    final alertes = _donnees!['alertes'] as List;
    final seances = _donnees!['prochaines_seances'] as List;
    final semaineCourante = _donnees!['semaine_courante'] as int;
    final semestreDonnees = (_donnees!['semestre'] as Map?) ?? const {};
    final resumeSemaine = (_donnees!['resume_semaine'] as Map?) ?? const {};
    final resumeHeures = ((resumeSemaine['heures'] as num?) ?? 0).toDouble();
    final libelleSemestre = semestreDonnees.isEmpty
        ? 'Semestre inconnu'
        : '${semestreDonnees['nom']} Â· ${semestreDonnees['annee']}';

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        LayoutBuilder(
          builder: (context, contraintes) {
            final largeur = contraintes.maxWidth;
            final colonnes = largeur > 1250 ? 4 : (largeur > 800 ? 3 : (largeur > 520 ? 2 : 1));
            final espace = 14.0;
            final taille = (largeur - espace * (colonnes - 1)) / colonnes;
            final cartes = [
              CarteIndicateur(
                libelle: 'SÃ©ances planifiÃ©es',
                valeur: '${indicateurs['seances']}',
                detail: 'Toutes semaines confondues',
                icone: Icons.event_note_outlined,
                couleur: AppCouleurs.bleu,
              ),
              CarteIndicateur(
                libelle: 'Heures planifiÃ©es',
                valeur: formaterHeures((indicateurs['heures_planifiees'] as num?) ?? 0),
                detail: 'Toutes semaines confondues',
                icone: Icons.schedule_outlined,
                couleur: AppCouleurs.teal,
              ),
              CarteIndicateur(
                libelle: 'Heures effectuÃ©es',
                valeur: formaterHeures((indicateurs['heures_effectuees'] as num?) ?? 0),
                detail: '${indicateurs['taux_realisation']} % de rÃ©alisation',
                icone: Icons.task_alt_outlined,
                couleur: AppCouleurs.vert,
              ),
              CarteIndicateur(
                libelle: 'Enseignants actifs',
                valeur: '${indicateurs['enseignants']}',
                detail: '${indicateurs['groupes']} groupes Â· ${indicateurs['salles']} salles',
                icone: Icons.groups_2_outlined,
                couleur: AppCouleurs.violet,
              ),
            ];
            return Wrap(
              spacing: espace,
              runSpacing: espace,
              children: [
                for (final carte in cartes) SizedBox(width: taille, child: carte),
              ],
            );
          },
        ),
        const SizedBox(height: 18),
        LayoutBuilder(
          builder: (context, contraintes) {
            final graphe = CarteSection(
              titre: 'Charge de la semaine $semaineCourante'
                  '${libelleNiveaux.isEmpty ? '' : ' Â· $libelleNiveaux'}',
              sousTitre: 'Heures de cours programmÃ©es par jour â€” $libelleSemestre Â· '
                  '${app.libelleSemaine(semaineCourante)}.',
              child: _grapheCharge(charge),
            );
            final alertesCarte = CarteSection(
              titre: 'Alertes',
              sousTitre: 'Points de vigilance dÃ©tectÃ©s automatiquement.',
              child: alertes.isEmpty
                  ? const Padding(
                      padding: EdgeInsets.symmetric(vertical: 24),
                      child: Center(
                        child: Column(
                          children: [
                            Icon(Icons.verified_outlined, color: AppCouleurs.vert, size: 34),
                            SizedBox(height: 8),
                            Text('Aucune alerte', style: TextStyle(color: AppCouleurs.texteDoux, fontSize: 12.5)),
                          ],
                        ),
                      ),
                    )
                  : Column(
                      children: [
                        for (final alerte in alertes.take(6))
                          Padding(
                            padding: const EdgeInsets.only(bottom: 12),
                            child: Row(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Container(
                                  width: 30,
                                  height: 30,
                                  decoration: BoxDecoration(
                                    color: AppCouleurs.ambre.withValues(alpha: 0.10),
                                    borderRadius: BorderRadius.circular(8),
                                  ),
                                  child: const Icon(Icons.warning_amber_rounded, size: 17, color: AppCouleurs.ambre),
                                ),
                                const SizedBox(width: 10),
                                Expanded(
                                  child: Text(
                                    '${alerte['message']}',
                                    style: const TextStyle(fontSize: 12, height: 1.4),
                                  ),
                                ),
                              ],
                            ),
                          ),
                      ],
                    ),
            );
            if (contraintes.maxWidth < 900) {
              return Column(
                children: [graphe, const SizedBox(height: 18), alertesCarte],
              );
            }
            return Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(flex: 3, child: graphe),
                const SizedBox(width: 18),
                Expanded(flex: 2, child: alertesCarte),
              ],
            );
          },
        ),
        const SizedBox(height: 18),
        CarteSection(
          titre: 'SÃ©ances de la semaine $semaineCourante'
              '${libelleNiveaux.isEmpty ? '' : ' Â· $libelleNiveaux'}',
          sousTitre: '$libelleSemestre Â· ${app.libelleSemaine(semaineCourante)} â€” '
              'toutes les sÃ©ances non annulÃ©es.',
          action: TextButton.icon(
            onPressed: () => _charger(),
            icon: const Icon(Icons.refresh, size: 16),
            label: const Text('Actualiser'),
          ),
          child: seances.isEmpty
              ? const EtatVide(
                  message: 'Aucune sÃ©ance programmÃ©e pour cette semaine.',
                  icone: Icons.event_busy_outlined,
                )
              : Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Scrollbar(
                      controller: _controleTable,
                      thumbVisibility: true,
                      trackVisibility: true,
                      notificationPredicate: (notification) =>
                          notification.metrics.axis == Axis.horizontal,
                      child: SingleChildScrollView(
                        controller: _controleTable,
                        scrollDirection: Axis.horizontal,
                        child: DataTable(
                        columnSpacing: 18,
                        horizontalMargin: 4,
                        columns: const [
                          DataColumn(label: Text('NIVEAU')),
                          DataColumn(label: Text('SEMESTRE')),
                          DataColumn(label: Text('ANNÃ‰E')),
                          DataColumn(label: Text('SEMAINE')),
                          DataColumn(label: Text('JOUR')),
                          DataColumn(label: Text('HORAIRE')),
                          DataColumn(label: Text('ECUE')),
                          DataColumn(label: Text('TYPE')),
                          DataColumn(label: Text('GROUPE(S)')),
                          DataColumn(label: Text('SALLE')),
                          DataColumn(label: Text('ENSEIGNANT')),
                          DataColumn(label: Text('STATUT')),
                        ],
                        rows: [
                          for (final seance in seances)
                            DataRow(
                              cells: [
                                DataCell(
                                  SizedBox(
                                    width: 140,
                                    child: Text(
                                      '${seance['niveau'] ?? 'â€”'}',
                                      overflow: TextOverflow.ellipsis,
                                    ),
                                  ),
                                ),
                                DataCell(
                                  SizedBox(
                                    width: 120,
                                    child: Text(
                                      '${seance['semestre'] ?? ''}',
                                      overflow: TextOverflow.ellipsis,
                                    ),
                                  ),
                                ),
                                DataCell(Text('${seance['annee'] ?? ''}')),
                                DataCell(Text('S${seance['semaine'] ?? semaineCourante}')),
                                DataCell(Text(_jour(seance['jour'] as int?))),
                                DataCell(Text('${seance['debut']} â€“ ${seance['fin']}')),
                                DataCell(
                                  SizedBox(
                                    width: 190,
                                    child: Text(
                                      '${seance['ecue']} Â· ${seance['ecue_nom']}',
                                      overflow: TextOverflow.ellipsis,
                                    ),
                                  ),
                                ),
                                DataCell(Pastille('${seance['type']}', couleur: _couleurType('${seance['type']}'))),
                                DataCell(Text('${seance['groupes']}')),
                                DataCell(Text('${seance['salle'] ?? 'â€”'}')),
                                DataCell(
                                  SizedBox(
                                    width: 150,
                                    child: Text(
                                      '${seance['enseignant']}',
                                      overflow: TextOverflow.ellipsis,
                                    ),
                                  ),
                                ),
                                DataCell(
                                  Pastille(
                                    '${seance['statut']}',
                                    couleur: _couleurStatut('${seance['statut']}'),
                                  ),
                                ),
                              ],
                            ),
                        ],
                      ),
                    ),
                  ),
                    const SizedBox(height: 10),
                    Text(
                      'Total semaine $semaineCourante : '
                      '${resumeSemaine['seances'] ?? seances.length} sÃ©ance(s), '
                      '${formaterHeures(resumeHeures)} programmÃ©es â€” sÃ©ances annulÃ©es exclues. '
                      'Faites dÃ©filer horizontalement pour voir toutes les colonnes.',
                      style: const TextStyle(
                        fontSize: 11.5,
                        color: AppCouleurs.texteDoux,
                      ),
                    ),
                  ],
                ),
        ),
      ],
    );
  }

  Widget _grapheCharge(Map<String, dynamic> charge) {
    final valeurs = [
      for (final jour in ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi'])
        (charge[jour] as num?)?.toDouble() ?? 0,
    ];
    final maxi = valeurs.fold<double>(1, (a, b) => a > b ? a : b);
    return SizedBox(
      height: 180,
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.end,
        children: [
          for (var i = 0; i < valeurs.length; i++) ...[
            Expanded(
              child: Column(
                mainAxisAlignment: MainAxisAlignment.end,
                children: [
                  Text(
                    valeurs[i] == 0 ? 'â€”' : formaterHeures(valeurs[i]),
                    style: const TextStyle(fontSize: 10.5, color: AppCouleurs.texteDoux, fontWeight: FontWeight.w600),
                  ),
                  const SizedBox(height: 6),
                  AnimatedContainer(
                    duration: const Duration(milliseconds: 350),
                    height: 26 + (125 * valeurs[i] / maxi),
                    margin: const EdgeInsets.symmetric(horizontal: 5),
                    decoration: BoxDecoration(
                      gradient: LinearGradient(
                        begin: Alignment.bottomCenter,
                        end: Alignment.topCenter,
                        colors: valeurs[i] == 0
                            ? [const Color(0xFFE2E8F0), const Color(0xFFE2E8F0)]
                            : [AppCouleurs.bleu, const Color(0xFF60A5FA)],
                      ),
                      borderRadius: const BorderRadius.vertical(top: Radius.circular(6)),
                    ),
                  ),
                  const SizedBox(height: 7),
                  Text(
                    ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam'][i],
                    style: const TextStyle(fontSize: 10.5, color: AppCouleurs.texteDoux, fontWeight: FontWeight.w600),
                  ),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }

  String _jour(int? jour) {
    const jours = ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi'];
    if (jour == null || jour < 0 || jour >= jours.length) return 'â€”';
    return jours[jour];
  }

  Color _couleurType(String type) => switch (type) {
        'CM' => AppCouleurs.bleu,
        'TD' => AppCouleurs.vert,
        'TP' => AppCouleurs.ambre,
        _ => AppCouleurs.texteDoux,
      };

  Color _couleurStatut(String statut) => switch (statut) {
        'effectuee' => AppCouleurs.vert,
        'annulee' => AppCouleurs.rouge,
        _ => AppCouleurs.bleu,
      };
}
