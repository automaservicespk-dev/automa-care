import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:material_ui/material_ui.dart';

import 'profile_client.dart';
import 'report_client.dart';

Future<Uint8List> syntheticReportImage() async {
  final recorder = ui.PictureRecorder();
  final canvas = Canvas(recorder);
  canvas.drawColor(Colors.white, BlendMode.src);
  final painter = TextPainter(
    textDirection: TextDirection.ltr,
    text: const TextSpan(
      style: TextStyle(
        color: Colors.black,
        fontSize: 32,
        fontWeight: FontWeight.w600,
      ),
      text: 'SYNTHETIC AUTOMA CARE\nTest: Example   Result: 42\nUnits: example   Reference range: example',
    ),
  )..layout(maxWidth: 1100);
  painter.paint(canvas, const Offset(24, 20));
  final picture = recorder.endRecording();
  final image = await picture.toImage(1200, 200);
  try {
    final bytes = await image.toByteData(format: ui.ImageByteFormat.png);
    if (bytes == null) throw StateError('PNG encoding failed');
    return bytes.buffer.asUint8List(bytes.offsetInBytes, bytes.lengthInBytes);
  } finally {
    image.dispose();
    picture.dispose();
    painter.dispose();
  }
}

class ReportPage extends StatefulWidget {
  const ReportPage({
    super.key,
    required this.client,
    required this.profile,
    this.makeImage = syntheticReportImage,
  });
  final ReportClient client;
  final String profile;
  final Future<Uint8List> Function() makeImage;
  @override
  State<ReportPage> createState() => _ReportPageState();
}

class _ReportPageState extends State<ReportPage> {
  bool _consent = false;
  bool _busy = false;
  String? _error;
  ReportScan? _result;

  Future<void> _scan() async {
    if (_busy || !_consent) return;
    setState(() {
      _busy = true;
      _error = null;
      _result = null;
    });
    try {
      final image = await widget.makeImage();
      final result = await widget.client.scan(widget.profile, image);
      if (mounted) setState(() => _result = result);
    } on ProfileRequestException catch (error) {
      if (mounted) {
        setState(
          () => _error = error.status == 404
              ? 'Local OCR is disabled or this profile is unavailable.'
              : error.status == 401
              ? 'Session expired. Return to profiles and sign in again.'
              : 'The local OCR request could not be completed.',
        );
      }
    } catch (_) {
      if (mounted) setState(() => _error = 'Local OCR is unavailable.');
    } finally {
      if (mounted) {
        setState(() {
          _busy = false;
          _consent = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Synthetic report scan')),
    body: ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const Text(
          'This preview creates a synthetic image locally. No real reports or camera uploads are accepted here.',
        ),
        CheckboxListTile(
          value: _consent,
          onChanged: _busy
              ? null
              : (v) => setState(() => _consent = v ?? false),
          title: const Text('I consent to processing this synthetic example'),
        ),
        FilledButton(
          onPressed: _consent && !_busy ? _scan : null,
          child: const Text('Scan synthetic example'),
        ),
        if (_busy) const LinearProgressIndicator(),
        if (_error != null) Semantics(liveRegion: true, child: Text(_error!)),
        if (_result != null) ...[
          const SizedBox(height: 16),
          SelectableText(_result!.text),
          for (final explanation in _result!.explanations) Text(explanation),
          Text(_result!.notice),
        ],
      ],
    ),
  );
}
