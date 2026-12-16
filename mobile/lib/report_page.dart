import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:material_ui/material_ui.dart';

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
  bool _consent = false, _busy = false, _verified = false;
  String? _error;
  ReportScan? _result;
  Map<String, String> _fields = {};
  List<Map<String, dynamic>> _history = [];
  ReportHistoryClient? get _store => widget.client is ReportHistoryClient
      ? widget.client as ReportHistoryClient
      : null;

  @override
  void initState() {
    super.initState();
    if (_store != null) _load();
  }

  Future<void> _load() async {
    try {
      final items = await _store!.reportHistory(widget.profile);
      if (mounted) setState(() => _history = items);
    } catch (_) {
      if (mounted) {
        setState(() => _error = 'Report history could not be loaded.');
      }
    }
  }

  Future<void> _scan() async {
    if (_busy || !_consent) return;
    setState(() {
      _busy = true;
      _error = null;
      _result = null;
      _verified = false;
    });
    try {
      final image = await widget.makeImage();
      final result = await widget.client.scan(widget.profile, image);
      if (mounted) {
        setState(() {
          _result = result;
          _fields = Map.of(result.fields);
        });
      }
    } catch (_) {
      if (mounted) {
        setState(
          () => _error = 'Local OCR is unavailable or the request failed.',
        );
      }
    } finally {
      if (mounted) {
        setState(() {
          _busy = false;
          _consent = false;
        });
      }
    }
  }

  Future<void> _save() async {
    final ticket = _result?.ticket;
    if (_busy || !_verified || ticket == null || _store == null) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await _store!.saveReport(widget.profile, ticket, _fields);
      if (mounted) {
        setState(() {
          _result = null;
          _verified = false;
        });
      }
      await _load();
    } catch (_) {
      if (mounted) {
        setState(
          () => _error = 'Could not save. Scan again if the review expired.',
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _delete(String id) async {
    if (_busy || _store == null) return;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Delete reviewed report?'),
        content: const Text('The local report will be removed.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Delete'),
          ),
        ],
      ),
    );
    if (!mounted || confirmed != true) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await _store!.deleteReport(widget.profile, id);
      await _load();
    } catch (_) {
      if (mounted) setState(() => _error = 'Could not delete the report.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Synthetic report scan')),
    body: ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const Text(
          'This preview creates a synthetic image locally. Do not use real reports.',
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
          if (_store != null && _result!.ticket != null) ...[
            const Text(
              'Check each extracted field against the synthetic image.',
            ),
            for (final key in ['test', 'result', 'units', 'reference_range'])
              TextFormField(
                key: ValueKey('${_result!.ticket}:$key'),
                initialValue: _fields[key] ?? '',
                maxLength: 80,
                decoration: InputDecoration(
                  labelText: key.replaceAll('_', ' '),
                ),
                onChanged: (value) {
                  _fields[key] = value;
                  if (_verified) setState(() => _verified = false);
                },
              ),
            CheckboxListTile(
              value: _verified,
              onChanged: _busy
                  ? null
                  : (v) => setState(() => _verified = v ?? false),
              title: const Text(
                'I verified these synthetic fields and consent to encrypted local storage',
              ),
            ),
            FilledButton(
              onPressed: _verified && !_busy ? _save : null,
              child: const Text('Save reviewed report'),
            ),
          ],
        ],
        if (_store != null) ...[
          const SizedBox(height: 24),
          const Text('Reviewed report history'),
          for (final report in _history)
            ListTile(
              title: Text(
                '${report['fields']['test']}: ${report['fields']['result']}',
              ),
              subtitle: Text(
                "${report['created_at']}\n${report['summary']['text']}\n${report['summary']['sources'][0]['url']}",
              ),
              trailing: IconButton(
                tooltip: 'Delete report',
                onPressed: _busy ? null : () => _delete(report['id'] as String),
                icon: const Icon(Icons.delete_outline),
              ),
            ),
        ],
      ],
    ),
  );
}
