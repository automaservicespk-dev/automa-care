import 'package:material_ui/material_ui.dart';

import 'health_context_client.dart';

class HealthContextPage extends StatefulWidget {
  const HealthContextPage({
    super.key,
    required this.client,
    required this.profile,
  });
  final HealthContextClient client;
  final String profile;
  @override
  State<HealthContextPage> createState() => _HealthContextPageState();
}

class _HealthContextPageState extends State<HealthContextPage> {
  final _conditions = TextEditingController();
  final _medications = TextEditingController();
  final _allergies = TextEditingController();
  Map<String, dynamic>? _context;
  bool _loaded = false;
  bool _busy = true,
      _consent = false,
      _interpreter = false,
      _accessible = false;
  String _style = 'standard';
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _conditions.dispose();
    _medications.dispose();
    _allergies.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final value = await widget.client.healthContext(widget.profile);
      if (mounted) {
        setState(() {
          _context = value;
          _loaded = true;
          _error = null;
        });
      }
    } catch (_) {
      if (mounted) {
        setState(() => _error = 'Could not load local health context.');
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  List<String> _labels(TextEditingController controller) => controller.text
      .split(',')
      .map((v) => v.trim())
      .where((v) => v.isNotEmpty)
      .toList();

  bool get _valid =>
      [_conditions, _medications, _allergies].every((controller) {
        final values = _labels(controller);
        return values.length <= 8 &&
            values.toSet().length == values.length &&
            values.every(RegExp(r'^synthetic_[a-z0-9_]{1,22}$').hasMatch);
      });

  Future<void> _save() async {
    if (_busy || !_consent || !_valid) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await widget.client.createHealthContext(widget.profile, {
        'conditions': _labels(_conditions),
        'medications': _labels(_medications),
        'allergies': _labels(_allergies),
        'communication_style': _style,
        'support_needs': [
          if (_interpreter) 'interpreter',
          if (_accessible) 'accessible_format',
        ],
      });
      _conditions.clear();
      _medications.clear();
      _allergies.clear();
      _consent = false;
      await _load();
    } catch (_) {
      if (mounted) {
        setState(() {
          _busy = false;
          _error = 'Could not save local health context.';
        });
      }
    }
  }

  Future<void> _delete() async {
    final id = _context?['id'] as String?;
    if (id == null || _busy) return;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Revoke health context?'),
        content: const Text(
          'The stored context will be deleted. Consent audit metadata remains.',
        ),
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
      await widget.client.deleteHealthContext(widget.profile, id);
      await _load();
    } catch (_) {
      if (mounted) {
        setState(() {
          _busy = false;
          _error = 'Could not delete local health context.';
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Synthetic health context')),
    body: ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const Text(
          'Only synthetic labels are allowed. Separate labels with commas, such as synthetic_example.',
        ),
        if (_busy) const LinearProgressIndicator(),
        if (_error != null) Semantics(liveRegion: true, child: Text(_error!)),
        if (!_busy && !_loaded)
          TextButton(
            onPressed: () {
              setState(() => _busy = true);
              _load();
            },
            child: const Text('Retry loading context'),
          ),
        if (_context != null) ...[
          for (final key in [
            'conditions',
            'medications',
            'allergies',
            'support_needs',
            'communication_style',
          ])
            ListTile(
              title: Text(key.replaceAll('_', ' ')),
              subtitle: Text('${_context![key]}'),
            ),
          FilledButton(
            onPressed: _busy ? null : _delete,
            child: const Text('Revoke and delete context'),
          ),
        ] else if (!_busy && _loaded) ...[
          for (final entry in [
            ('Conditions', _conditions),
            ('Medications', _medications),
            ('Allergies', _allergies),
          ])
            TextField(
              controller: entry.$2,
              enabled: !_busy,
              decoration: InputDecoration(labelText: entry.$1),
              onChanged: (_) => setState(() => _consent = false),
            ),
          CheckboxListTile(
            value: _interpreter,
            onChanged: (v) => setState(() {
              _interpreter = v ?? false;
              _consent = false;
            }),
            title: const Text('Interpreter support'),
          ),
          CheckboxListTile(
            value: _accessible,
            onChanged: (v) => setState(() {
              _accessible = v ?? false;
              _consent = false;
            }),
            title: const Text('Accessible format'),
          ),
          SwitchListTile(
            value: _style == 'step_by_step',
            onChanged: (v) => setState(() {
              _style = v ? 'step_by_step' : 'standard';
              _consent = false;
            }),
            title: const Text('Step-by-step communication'),
          ),
          CheckboxListTile(
            value: _consent,
            onChanged: (v) => setState(() => _consent = v ?? false),
            title: const Text(
              'Consent to storing and using this context across conversations',
            ),
          ),
          FilledButton(
            onPressed: _consent && _valid ? _save : null,
            child: const Text('Save health context'),
          ),
        ],
      ],
    ),
  );
}
