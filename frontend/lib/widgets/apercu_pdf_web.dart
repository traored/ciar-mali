import 'dart:js_interop';
import 'dart:typed_data';
import 'dart:ui_web' as ui_web;

import 'package:flutter/material.dart';
import 'package:web/web.dart' as web;

/// Aperçu PDF web : le document est converti en URL `blob:` puis rendu dans
/// une iframe. Rien n'est téléchargé, l'URL est libérée à la fermeture.
Widget apercuPdf(Uint8List octets, {required String nomFichier}) {
  return _ApercuPdfWeb(octets: octets, nomFichier: nomFichier);
}

class _ApercuPdfWeb extends StatefulWidget {
  const _ApercuPdfWeb({required this.octets, required this.nomFichier});

  final Uint8List octets;
  final String nomFichier;

  @override
  State<_ApercuPdfWeb> createState() => _ApercuPdfWebState();
}

class _ApercuPdfWebState extends State<_ApercuPdfWeb> {
  static int _compteur = 0;

  late final String _viewType;
  late final String _url;

  @override
  void initState() {
    super.initState();
    final blob = web.Blob(
      [widget.octets.toJS].toJS,
      web.BlobPropertyBag(type: 'application/pdf'),
    );
    _url = web.URL.createObjectURL(blob);
    _viewType = 'apercu-pdf-${_compteur++}';
    ui_web.platformViewRegistry.registerViewFactory(_viewType, (int viewId) {
      return web.HTMLIFrameElement()
        ..src = _url
        ..title = widget.nomFichier
        ..style.width = '100%'
        ..style.height = '100%'
        ..style.border = 'none';
    });
  }

  @override
  void dispose() {
    web.URL.revokeObjectURL(_url);
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return HtmlElementView(viewType: _viewType);
  }
}
