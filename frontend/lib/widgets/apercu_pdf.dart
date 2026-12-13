import 'dart:typed_data';

import 'package:flutter/widgets.dart';

import 'apercu_pdf_stub.dart'
    if (dart.library.js_interop) 'apercu_pdf_web.dart'
    as implementation;

/// Affiche un PDF dans l'interface, sans le télécharger.
///
/// Sur le web, le document est rendu dans une iframe à partir d'une URL
/// `blob:` (le fichier reste en mémoire, aucun téléchargement n'est déclenché).
/// Sur les plateformes sans navigateur, un message de repli est affiché.
Widget apercuPdf(Uint8List octets, {required String nomFichier}) {
  return implementation.apercuPdf(octets, nomFichier: nomFichier);
}
