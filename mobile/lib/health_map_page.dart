import 'package:material_ui/material_ui.dart';

import 'health_map_client.dart';
import 'facility_page.dart';
import 'profile_client.dart';

class HealthMapPage extends StatefulWidget {
  const HealthMapPage({super.key, required this.client, required this.profile});
  final HealthMapClient client;
  final String profile;

  @override
  State<HealthMapPage> createState() => _HealthMapPageState();
}

class _HealthMapPageState extends State<HealthMapPage> {
  final _label = TextEditingController(text: 'synthetic_visit');
  final _day = TextEditingController();
  final _time = TextEditingController(text: '10:00');
  bool _consent = false;
  bool _busy = false;
  String? _error;
  List<HealthMapEntry> _entries = [];

  @override
  void initState() {
    super.initState();
    _day.text = DateTime.now().toUtc().toIso8601String().substring(0, 10);
    _run(() async {});
  }

  @override
  void dispose() {
    _label.dispose();
    _day.dispose();
    _time.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function() action) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await action();
      final entries = await widget.client.healthMap(widget.profile);
      if (mounted) setState(() => _entries = entries);
    } on ProfileRequestException catch (error) {
      if (mounted) {
        setState(
          () => _error = error.status == 401
              ? 'Session expired. Sign in again.'
              : 'Request rejected. Check the date and time.',
        );
      }
    } catch (_) {
      if (mounted) setState(() => _error = 'Local server unavailable.');
    } finally {
      if (mounted) {
        setState(() {
          _busy = false;
          _consent = false;
        });
      }
    }
  }

  Future<void> _create() async {
    if (!_consent) return;
    if (!RegExp(r'^synthetic_[a-z0-9_]{1,22}$').hasMatch(_label.text) ||
        !RegExp(r'^\d{4}-\d{2}-\d{2}$').hasMatch(_day.text) ||
        !RegExp(r'^([01][0-9]|2[0-3]):[0-5][0-9]$').hasMatch(_time.text)) {
      setState(
        () => _error = 'Use a synthetic_ label, YYYY-MM-DD and HH:MM UTC.',
      );
      return;
    }
    await _run(
      () => widget.client.createAppointment(
        widget.profile,
        _label.text,
        _day.text,
        _time.text,
      ),
    );
  }

  Future<void> _delete(String id) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Delete appointment note?'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Delete'),
          ),
        ],
      ),
    );
    if (confirmed == true && mounted) {
      await _run(() => widget.client.deleteAppointment(widget.profile, id));
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Health Map')),
    body: ListView(
      padding: const EdgeInsets.all(24),
      children: [
        if (widget.client is FacilityClient)
          FilledButton(
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute<void>(
                builder: (_) => FacilityPage(
                  client: widget.client as FacilityClient,
                  profile: widget.profile,
                ),
              ),
            ),
            child: const Text('Search fictional facilities'),
          ),
        const Text(
          'Synthetic timeline in UTC. Appointment notes do not book a visit. Device monitoring is disabled.',
        ),
        if (_error != null) Text(_error!),
        for (final entry in _entries)
          Card(
            child: Column(
              children: [
                ListTile(
                  title: Text(entry.label),
                  subtitle: Text(
                    '${entry.day} ${entry.timeUtc} UTC · ${entry.kind} · ${entry.status}',
                  ),
                ),
                if (entry.kind == 'appointment')
                  Wrap(
                    children: [
                      if (entry.status == 'planned')
                        TextButton(
                          onPressed: _busy
                              ? null
                              : () => _run(
                                  () => widget.client.cancelAppointment(
                                    widget.profile,
                                    entry.id,
                                  ),
                                ),
                          child: const Text('Cancel note'),
                        ),
                      TextButton(
                        onPressed: _busy ? null : () => _delete(entry.id),
                        child: const Text('Delete'),
                      ),
                    ],
                  ),
              ],
            ),
          ),
        TextButton(
          onPressed: _busy ? null : () => _run(() async {}),
          child: const Text('Refresh'),
        ),
        const Text('Record a synthetic appointment note'),
        TextField(
          controller: _label,
          autocorrect: false,
          enableSuggestions: false,
          decoration: const InputDecoration(labelText: 'Synthetic label'),
        ),
        TextField(
          controller: _day,
          decoration: const InputDecoration(labelText: 'Date (YYYY-MM-DD)'),
        ),
        TextField(
          controller: _time,
          decoration: const InputDecoration(labelText: 'Time (HH:MM UTC)'),
        ),
        CheckboxListTile(
          value: _consent,
          onChanged: _busy
              ? null
              : (v) => setState(() => _consent = v ?? false),
          title: const Text(
            'I consent to storing this synthetic appointment note locally',
          ),
        ),
        FilledButton(
          onPressed: _busy || !_consent ? null : _create,
          child: const Text('Save appointment note'),
        ),
      ],
    ),
  );
}
