import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../state/app_state.dart';
import '../theme.dart';
import '../widgets/ui.dart';

/// Paramétrage des heures dues annuelles des enseignants permanents.
///
/// Les vacataires n'ont pas d'heures dues : toutes leurs heures effectuées
/// sont considérées comme des heures supplémentaires. Pour un permanent, les
/// heures supplémentaires correspondent au dépassement de ses heures
/// effectuées au-delà du volume dû pour son grade.
class ParametresHeuresPage extends StatefulWidget {
  const ParametresHeuresPage({super.key});

  @override
  State<ParametresHeuresPage> createState() => _ParametresHeuresPageState();
}

class _ParametresHeuresPageState extends State<ParametresHeuresPage> {
  final Map<String, TextEditingController> _controleurs = {};
  bool _chargement = true;
  bool _enregistrement = false;
  String? _erreur;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _charger());
  }

  @override
  void dispose() {
    for (final controleur in _controleurs.values) {
      controleur.dispose();
    }
    super.dispose();
  }

  void _remplir(Map<String, dynamic> bareme) {
    for (final entree in bareme.entries) {
      _controleurs
          .putIfAbsent(entree.key, () => TextEditingController())
          .text = '${entree.value}';
    }
  }

  Future<void> _charger() async {
    if (!mounted) return;
    setState(() {
      _chargement = true;
      _erreur = null;
    });
    try {
      final app = context.read<AppState>();
      final donnees =
          await app.api.get('/parametres/heures-dues') as Map<String, dynamic>;
      final brut = donnees['heures_dues'];
      if (brut is Map) {
        final bareme = <String, dynamic>{
          for (final entree in brut.entries) '${entree.key}': entree.value,
        };
        app.heuresDuesParGrade = {
          for (final entree in bareme.entries)
            entree.key: entree.value is num
                ? (entree.value as num).toInt()
                : int.tryParse('${entree.value}') ?? 0,
        };
        _remplir(bareme);
      }
    } catch (e) {
      if (!mounted) return;
      setState(() => _erreur = e.toString());
    } finally {
      if (mounted) setState(() => _chargement = false);
    }
  }

  Future<void> _enregistrer() async {
    final bareme = <String, int>{};
    for (final entree in _controleurs.entries) {
      final texte = entree.value.text.trim();
      final valeur = int.tryParse(texte);
      if (valeur == null || valeur < 0) {
        afficherMessage(
          context,
          'Heures invalides pour « ${entree.key} » : saisissez un nombre entier positif.',
          erreur: true,
        );
        return;
      }
      bareme[entree.key] = valeur;
    }
    setState(() => _enregistrement = true);
    try {
      final app = context.read<AppState>();
      final donnees = await app.api.put('/parametres/heures-dues', {
        'valeurs': bareme,
      });
      final brut = donnees['heures_dues'];
      if (brut is Map) {
        app.heuresDuesParGrade = {
          for (final entree in brut.entries)
            '${entree.key}': entree.value is num
                ? (entree.value as num).toInt()
                : int.tryParse('${entree.value}') ?? 0,
        };
      } else {
        app.heuresDuesParGrade = bareme;
      }
      if (mounted) {
        afficherMessage(context, 'Barème des heures dues enregistré.');
      }
    } catch (e) {
      if (mounted) afficherMessage(context, e.toString(), erreur: true);
    } finally {
      if (mounted) setState(() => _enregistrement = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = context.watch<AppState>();
    final grades = app.heuresDuesParGrade.keys.toList();
    // Tant que le serveur n'a pas répondu, on affiche le barème de secours.
    if (_controleurs.isEmpty && app.heuresDuesParGrade.isNotEmpty) {
      _remplir(app.heuresDuesParGrade);
    }

    return SingleChildScrollView(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          EntetePage(
            titre: 'Heures dues par grade',
            sousTitre:
                'Volumes annuels des enseignants permanents. Les vacataires '
                'n\'ont pas d\'heures dues : leurs heures effectuées sont '
                'intégralement des heures supplémentaires.',
            actions: [
              OutlinedButton.icon(
                onPressed: _chargement ? null : _charger,
                icon: const Icon(Icons.refresh, size: 18),
                label: const Text('Actualiser'),
              ),
              ElevatedButton.icon(
                onPressed: _chargement || _enregistrement ? null : _enregistrer,
                icon: _enregistrement
                    ? const SizedBox(
                        width: 16,
                        height: 16,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: Colors.white,
                        ),
                      )
                    : const Icon(Icons.save_outlined, size: 18),
                label: const Text('Enregistrer'),
              ),
            ],
          ),
          const SizedBox(height: 20),
          CarteSection(
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Icon(
                  Icons.info_outline,
                  size: 20,
                  color: AppCouleurs.bleu,
                ),
                const SizedBox(width: 10),
                const Expanded(
                  child: Text(
                    'Les heures supplémentaires d\'un permanent correspondent '
                    'à ses heures effectuées au-delà de ses heures dues. '
                    'Le dépassement ne déclenche plus d\'alerte.',
                    style: TextStyle(fontSize: 12.5, color: AppCouleurs.texteDoux),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 18),
          if (_chargement && _controleurs.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 60),
              child: Center(child: CircularProgressIndicator()),
            )
          else if (_erreur != null)
            CarteSection(
              child: EtatVide(
                message: _erreur!,
                icone: Icons.cloud_off_outlined,
                action: ElevatedButton(
                  onPressed: _charger,
                  child: const Text('Réessayer'),
                ),
              ),
            )
          else
            CarteSection(
              titre: 'Barème des heures dues',
              sousTitre:
                  'Modifiez le volume annuel de chaque grade puis enregistrez.',
              child: LayoutBuilder(
                builder: (context, contraintes) {
                  final largeur = contraintes.maxWidth;
                  final colonnes = largeur > 980
                      ? 3
                      : (largeur > 620 ? 2 : 1);
                  const espace = 14.0;
                  final taille =
                      (largeur - espace * (colonnes - 1)) / colonnes;
                  return Wrap(
                    spacing: espace,
                    runSpacing: espace,
                    children: [
                      for (final grade in grades)
                        SizedBox(
                          width: taille,
                          child: _carteGrade(grade),
                        ),
                    ],
                  );
                },
              ),
            ),
        ],
      ),
    );
  }

  Widget _carteGrade(String grade) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: AppCouleurs.bleu.withValues(alpha: 0.04),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppCouleurs.bordure),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            grade,
            style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 10),
          TextField(
            controller: _controleurs[grade],
            keyboardType: TextInputType.number,
            decoration: const InputDecoration(
              labelText: 'Heures dues par an',
              suffixText: 'h',
              isDense: true,
            ),
          ),
        ],
      ),
    );
  }
}
