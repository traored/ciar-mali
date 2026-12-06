import 'dart:typed_data';

import 'package:flutter/material.dart';

/// Repli hors navigateur : l'aperçu intégré n'est pas disponible.
Widget apercuPdf(Uint8List octets, {required String nomFichier}) {
  return const Center(
    child: Padding(
      padding: EdgeInsets.all(24),
      child: Text(
        "L'aperçu PDF n'est disponible que dans le navigateur web.",
        textAlign: TextAlign.center,
      ),
    ),
  );
}
