import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../crud/configs.dart';
import '../crud/generic_crud_page.dart';
import '../state/app_state.dart';
import '../theme.dart';
import '../widgets/ui.dart';
import 'notes/commun.dart';

const String _mimeXlsx =
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';

String _nettoyerNomFichier(String valeur) {
  final nettoye = valeur
      .replaceAll(RegExp(r'[^A-Za-z0-9._-]+'), '-')
      .replaceAll(RegExp(r'^-+|-+$'), '');
  return nettoye.isEmpty ? 'toutes' : nettoye;
}

String _nomFichierExportLecteurs(int? niveauId, String? annee) {
  final parties = <String>[
    'etudiants',
    'lecteurs',
    if (niveauId != null) 'niveau-$niveauId',
    if (annee != null && annee.isNotEmpty) _nettoyerNomFichier(annee),
  ];
  return '${parties.join('_')}.xlsx';
}

class UsersPage extends StatefulWidget {
  const UsersPage({super.key});

  @override
  State<UsersPage> createState() => _UsersPageState();
}

class _UsersPageState extends State<UsersPage> {
  bool _creation = false;
  bool _chargementHistorique = false;
  bool _exportEnCours = false;

  Future<void> _ouvrirHistoriqueConnexions() async {
    final app = context.read<AppState>();
    setState(() => _chargementHistorique = true);
    try {
      final donnees = await app.api.get('/utilisateurs/historique-connexions');
      final lignes = (donnees as List)
          .whereType<Map>()
          .map((e) => Map<String, dynamic>.from(e))
          .toList();
      if (!mounted) return;
      await showDialog<void>(
        context: context,
        builder: (context) => _DialogueHistoriqueConnexions(lignes: lignes),
      );
    } catch (e) {
      if (mounted) afficherMessage(context, e.toString(), erreur: true);
    } finally {
      if (mounted) setState(() => _chargementHistorique = false);
    }
  }

  Future<void> _creerComptesParDefaut() async {
    final app = context.read<AppState>();
    final confirme = await confirmer(
      context,
      titre: 'Comptes par défaut',
      message:
          'Un compte sera créé pour chaque étudiant et enseignant qui n’en possède pas encore.\n\n'
          'Identifiant : prénom (prénom2, prénom3… en cas de doublon)\n'
          'Mot de passe : matricule\n\n'
          'Les comptes existants ne seront ni modifiés ni supprimés.',
      action: 'Créer les comptes',
      danger: false,
    );
    if (!confirme || !mounted) return;
    setState(() => _creation = true);
    try {
      final reponse = await app.api.post(
        '/utilisateurs/comptes-par-defaut',
        {},
      );
      await app.rafraichir();
      if (!mounted) return;
      await showDialog<void>(
        context: context,
        builder: (context) => _DialogueComptesParDefaut(donnees: reponse),
      );
    } catch (e) {
      if (mounted) afficherMessage(context, e.toString(), erreur: true);
    } finally {
      if (mounted) setState(() => _creation = false);
    }
  }

  Future<bool> _exporterLecteurs(int? niveauId, String? annee) async {
    final app = context.read<AppState>();
    setState(() => _exportEnCours = true);
    try {
      final parametres = <String, dynamic>{};
      if (niveauId != null) parametres['niveau_id'] = niveauId;
      if (annee != null && annee.isNotEmpty) parametres['annee'] = annee;
      final octets = await app.api.octets(
        '/utilisateurs/exporter-lecteurs',
        parametres,
      );
      final nomFichier = _nomFichierExportLecteurs(niveauId, annee);
      telechargerOctets(octets, nomFichier, _mimeXlsx);
      if (mounted) afficherMessage(context, 'Export téléchargé : $nomFichier');
      return true;
    } catch (e) {
      if (mounted) afficherMessage(context, e.toString(), erreur: true);
      return false;
    } finally {
      if (mounted) setState(() => _exportEnCours = false);
    }
  }

  void _ouvrirExportLecteurs() {
    final app = context.read<AppState>();
    showDialog<void>(
      context: context,
      builder: (context) => _DialogueExportLecteurs(
        app: app,
        enCours: _exportEnCours,
        onExporter: _exporterLecteurs,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final app = context.watch<AppState>();
    if (!app.estAdmin) {
      return const Center(
        child: EtatVide(
          message:
              'Seul un administrateur peut gérer les comptes utilisateurs.',
          icone: Icons.lock_outline,
        ),
      );
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Container(
          color: Colors.white,
          padding: const EdgeInsets.fromLTRB(24, 16, 24, 14),
          child: Row(
            children: [
              Container(
                width: 34,
                height: 34,
                decoration: BoxDecoration(
                  color: AppCouleurs.violet.withValues(alpha: 0.09),
                  borderRadius: BorderRadius.circular(9),
                ),
                child: const Icon(
                  Icons.admin_panel_settings_outlined,
                  size: 18,
                  color: AppCouleurs.violet,
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  'Rôles : administrateur (tous droits), gestionnaire (édition des référentiels et séances), '
                  'enseignant (ses séances et son relevé d’heures), lecteur (consultation), '
                  'responsable de classe (suivi cours et séances de sa classe), '
                  'superviseur surveillances (emploi du temps, surveillances et messages).',
                  style: TextStyle(
                    fontSize: 11.5,
                    color: AppCouleurs.texteDoux.withValues(alpha: 0.95),
                  ),
                ),
              ),
              const SizedBox(width: 14),
              OutlinedButton.icon(
                onPressed:
                    _chargementHistorique ? null : _ouvrirHistoriqueConnexions,
                icon: _chargementHistorique
                    ? const SizedBox(
                        width: 16,
                        height: 16,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Icon(Icons.history, size: 18),
                label: const Text('Historique connexion'),
              ),
              const SizedBox(width: 10),
              OutlinedButton.icon(
                onPressed: _exportEnCours ? null : _ouvrirExportLecteurs,
                icon: _exportEnCours
                    ? const SizedBox(
                        width: 16,
                        height: 16,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Icon(Icons.file_download_outlined, size: 18),
                label: const Text('Exporter étudiants'),
              ),
              const SizedBox(width: 10),
              FilledButton.icon(
                onPressed: _creation ? null : _creerComptesParDefaut,
                icon: _creation
                    ? const SizedBox(
                        width: 16,
                        height: 16,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Icon(Icons.person_add_alt_1_outlined, size: 18),
                label: const Text('Comptes par défaut'),
              ),
            ],
          ),
        ),
        const Divider(height: 1),
        const Expanded(child: GenericCrudPage(config: configUtilisateurs)),
      ],
    );
  }
}

class _DialogueComptesParDefaut extends StatelessWidget {
  final Map<String, dynamic> donnees;

  const _DialogueComptesParDefaut({required this.donnees});

  @override
  Widget build(BuildContext context) {
    final comptes = ((donnees['comptes'] as List?) ?? [])
        .map((element) => Map<String, dynamic>.from(element as Map))
        .toList();
    final ignores = ((donnees['ignores'] as List?) ?? [])
        .map((element) => Map<String, dynamic>.from(element as Map))
        .toList();
    final etudiants = (donnees['etudiants_crees'] as num?)?.toInt() ?? 0;
    final enseignants = (donnees['enseignants_crees'] as num?)?.toInt() ?? 0;
    return AlertDialog(
      title: const Text(
        'Comptes par défaut',
        style: TextStyle(fontWeight: FontWeight.w800),
      ),
      content: SizedBox(
        width: 680,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                Pastille('$etudiants étudiant(s)', couleur: AppCouleurs.bleu),
                Pastille(
                  '$enseignants enseignant(s)',
                  couleur: AppCouleurs.teal,
                ),
                if (ignores.isNotEmpty)
                  Pastille(
                    '${ignores.length} ignoré(s)',
                    couleur: AppCouleurs.ambre,
                  ),
              ],
            ),
            const SizedBox(height: 12),
            Text(
              comptes.isEmpty
                  ? 'Tous les étudiants et enseignants disposent déjà d’un compte.'
                  : 'Communiquez ces identifiants aux intéressés. Le mot de passe par défaut est le matricule.',
              style: const TextStyle(
                fontSize: 12.5,
                color: AppCouleurs.texteDoux,
              ),
            ),
            if (comptes.isNotEmpty) ...[
              const SizedBox(height: 12),
              SizedBox(
                height: 360,
                child: SingleChildScrollView(
                  child: DataTable(
                    columnSpacing: 18,
                    horizontalMargin: 4,
                    columns: const [
                      DataColumn(label: Text('IDENTIFIANT')),
                      DataColumn(label: Text('NOM COMPLET')),
                      DataColumn(label: Text('RÔLE')),
                      DataColumn(label: Text('MOT DE PASSE')),
                    ],
                    rows: [
                      for (final compte in comptes)
                        DataRow(
                          cells: [
                            DataCell(
                              Text(
                                '${compte['identifiant'] ?? ''}',
                                style: const TextStyle(
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                            ),
                            DataCell(Text('${compte['nom_complet'] ?? ''}')),
                            DataCell(Text('${compte['role'] ?? ''}')),
                            DataCell(Text('${compte['mot_de_passe'] ?? ''}')),
                          ],
                        ),
                    ],
                  ),
                ),
              ),
            ],
            if (ignores.isNotEmpty) ...[
              const SizedBox(height: 12),
              const Text(
                'Enseignants ignorés (matricule manquant)',
                style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13),
              ),
              const SizedBox(height: 4),
              for (final ignore in ignores)
                Text(
                  '• ${ignore['nom_complet'] ?? '—'} — ${ignore['motif'] ?? ''}',
                  style: const TextStyle(fontSize: 12),
                ),
            ],
          ],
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
}

class _DialogueHistoriqueConnexions extends StatelessWidget {
  final List<Map<String, dynamic>> lignes;

  const _DialogueHistoriqueConnexions({required this.lignes});

  String _formaterDate(dynamic valeur) {
    final brut = '$valeur'.trim();
    if (brut.isEmpty || brut == 'null') return '—';
    final date = DateTime.tryParse(brut)?.toLocal();
    if (date == null) return brut;
    String deux(int v) => v.toString().padLeft(2, '0');
    return '${deux(date.day)}/${deux(date.month)}/${date.year} ${deux(date.hour)}:${deux(date.minute)}';
  }

  String _libelleRole(String role) => switch (role) {
        'admin' => 'Administrateur',
        'gestionnaire' => 'Gestionnaire',
        'enseignant' => 'Enseignant',
        'responsable_classe' => 'Responsable de classe',
        'superviseur' => 'Superviseur',
        _ => 'Lecteur',
      };

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text(
        'Historique des connexions',
        style: TextStyle(fontWeight: FontWeight.w800),
      ),
      content: SizedBox(
        width: 920,
        child: lignes.isEmpty
            ? const Padding(
                padding: EdgeInsets.symmetric(vertical: 24),
                child: Text(
                  'Aucune connexion enregistrée pour le moment.',
                  style: TextStyle(color: AppCouleurs.texteDoux),
                ),
              )
            : Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    '${lignes.length} utilisateur(s) se sont déjà connecté(s) à l’application.',
                    style: const TextStyle(
                      fontSize: 12.5,
                      color: AppCouleurs.texteDoux,
                    ),
                  ),
                  const SizedBox(height: 12),
                  Flexible(
                    child: SingleChildScrollView(
                      child: SingleChildScrollView(
                        scrollDirection: Axis.horizontal,
                        child: DataTable(
                          columnSpacing: 20,
                          horizontalMargin: 4,
                          columns: const [
                            DataColumn(label: Text('PRÉNOM')),
                            DataColumn(label: Text('NOM')),
                            DataColumn(label: Text('MATRICULE')),
                            DataColumn(label: Text('RÔLE')),
                            DataColumn(label: Text('IDENTIFIANT')),
                            DataColumn(label: Text('DERNIÈRE CONNEXION')),
                          ],
                          rows: [
                            for (final ligne in lignes)
                              DataRow(
                                cells: [
                                  DataCell(Text('${ligne['prenom'] ?? ''}')),
                                  DataCell(Text('${ligne['nom'] ?? ''}')),
                                  DataCell(Text('${ligne['matricule'] ?? ''}')),
                                  DataCell(
                                    Text(_libelleRole('${ligne['role'] ?? ''}')),
                                  ),
                                  DataCell(
                                    Text(
                                      '${ligne['identifiant'] ?? ''}',
                                      style: const TextStyle(
                                        fontWeight: FontWeight.w600,
                                      ),
                                    ),
                                  ),
                                  DataCell(
                                    Text(
                                      _formaterDate(ligne['derniere_connexion']),
                                    ),
                                  ),
                                ],
                              ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ],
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
}

class _DialogueExportLecteurs extends StatefulWidget {
  final AppState app;
  final bool enCours;
  final Future<bool> Function(int? niveauId, String? annee) onExporter;

  const _DialogueExportLecteurs({
    required this.app,
    required this.enCours,
    required this.onExporter,
  });

  @override
  State<_DialogueExportLecteurs> createState() =>
      _DialogueExportLecteursState();
}

class _DialogueExportLecteursState extends State<_DialogueExportLecteurs> {
  int? _niveauId;
  String? _annee;

  @override
  Widget build(BuildContext context) {
    final annees = widget.app.anneesFiltre;
    final anneeExportee =
        _annee != null && annees.contains(_annee) ? _annee : null;
    return AlertDialog(
      title: const Text(
        'Exporter les comptes étudiants',
        style: TextStyle(fontWeight: FontWeight.w800),
      ),
      content: SizedBox(
        width: 440,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Le fichier XLSX contient une ligne par inscription correspondante. '
              'Aucun mot de passe ni jeton n’est exporté.',
              style: TextStyle(fontSize: 12.5, color: AppCouleurs.texteDoux),
            ),
            const SizedBox(height: 14),
            selecteurNiveau(
              widget.app,
              _niveauId,
              (valeur) => setState(() => _niveauId = valeur),
              tous: true,
              largeur: double.infinity,
            ),
            const SizedBox(height: 12),
            DropdownButtonFormField<String?>(
              key: ValueKey<String?>(anneeExportee),
              initialValue: anneeExportee,
              isExpanded: true,
              decoration: const InputDecoration(
                labelText: 'Année',
                isDense: true,
              ),
              items: [
                const DropdownMenuItem<String?>(
                  value: null,
                  child: Text('Toutes les années'),
                ),
                for (final annee in annees)
                  DropdownMenuItem<String?>(
                    value: annee,
                    child: Text(annee, overflow: TextOverflow.ellipsis),
                  ),
              ],
              onChanged: (valeur) => setState(() => _annee = valeur),
            ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: widget.enCours ? null : () => Navigator.pop(context),
          child: const Text('Annuler'),
        ),
        FilledButton.icon(
          onPressed: widget.enCours
              ? null
              : () async {
                  final reussi =
                      await widget.onExporter(_niveauId, anneeExportee);
                  if (reussi && context.mounted) Navigator.pop(context);
                },
          icon: widget.enCours
              ? const SizedBox(
                  width: 16,
                  height: 16,
                  child: CircularProgressIndicator(strokeWidth: 2),
                )
              : const Icon(Icons.download_outlined, size: 18),
          label: Text(widget.enCours ? 'Export…' : 'Exporter'),
        ),
      ],
    );
  }
}
