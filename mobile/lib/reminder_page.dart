import 'package:material_ui/material_ui.dart';

import 'local_notice_bridge.dart';
import 'notification_client.dart';
import 'notification_page.dart';
import 'profile_client.dart';
import 'reminder_client.dart';
import 'wellness_client.dart';
import 'wellness_page.dart';

class ReminderPage extends StatefulWidget {
  const ReminderPage({super.key, required this.client, required this.profile});
  final ReminderClient client;
  final String profile;

  @override
  State<ReminderPage> createState() => _ReminderPageState();
}

class _ReminderPageState extends State<ReminderPage> {
  final _label = TextEditingController(text: 'synthetic_reminder');
  final _time = TextEditingController(text: '12:00');
  bool _consent = false;
  bool _busy = false;
  String? _error;
  ReminderDay? _day;

  @override
  void initState() {
    super.initState();
    _run(() async {});
  }

  @override
  void dispose() {
    _label.dispose();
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
      final day = await widget.client.reminderDay(widget.profile);
      if (mounted) setState(() => _day = day);
    } on ProfileRequestException catch (error) {
      if (mounted) {
        setState(
          () => _error = error.status == 401
              ? 'Session expired. Sign in again.'
              : 'Request rejected. Check the time and reminder status.',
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
        !RegExp(r'^([01][0-9]|2[0-3]):[0-5][0-9]$').hasMatch(_time.text)) {
      setState(
        () => _error = 'Use a synthetic_ label and a UTC time such as 12:00.',
      );
      return;
    }
    await _run(
      () =>
          widget.client.createReminder(widget.profile, _label.text, _time.text),
    );
  }

  Future<void> _schedule(CareReminder item) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Schedule a generic Android notice?'),
        content: const Text(
          'One notice at the next matching UTC time. It may be delayed by Android. No health details appear on the lock screen.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Continue'),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) return;
    try {
      final ok = await LocalNoticeBridge.schedule(
        item.id,
        LocalNoticeBridge.nextUtcTime(item.timeUtc, DateTime.now()),
      );
      if (mounted) {
        setState(
          () => _error = ok
              ? 'One generic notice scheduled.'
              : 'Android notification permission unavailable.',
        );
      }
    } catch (_) {
      if (mounted) setState(() => _error = 'Android scheduling unavailable.');
    }
  }

  Future<void> _cancelNotice(String id) async {
    try {
      await LocalNoticeBridge.cancel(id);
      if (mounted) setState(() => _error = 'Local notice cancelled.');
    } catch (_) {
      if (mounted) setState(() => _error = 'Could not cancel local notice.');
    }
  }

  Future<void> _delete(String id) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Delete reminder?'),
        content: const Text('Its local marks will also be deleted.'),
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
      await _run(() => widget.client.deleteReminder(widget.profile, id));
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: const Text('Synthetic reminders'),
      actions: [
        if (widget.client is WellnessClient)
          IconButton(
            tooltip: 'Wellness summary',
            icon: const Icon(Icons.insights),
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute<void>(
                builder: (_) => WellnessPage(
                  client: widget.client as WellnessClient,
                  profile: widget.profile,
                ),
              ),
            ),
          ),
        if (widget.client is NotificationClient)
          IconButton(
            tooltip: 'Scheduled notices',
            icon: const Icon(Icons.notifications_outlined),
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute<void>(
                builder: (_) => NotificationPage(
                  client: widget.client as NotificationClient,
                  profile: widget.profile,
                ),
              ),
            ),
          ),
      ],
    ),
    body: ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const Text(
          'Local check-ins and optional one-time Android notices. Times are UTC. No medication advice.',
        ),
        if (_error != null) Text(_error!),
        if (_day != null) ...[
          Text(
            'Daily summary · ${_day!.dayUtc} UTC',
            style: Theme.of(context).textTheme.titleLarge,
          ),
          Text(
            'Due ${_day!.summary['due'] ?? 0} · Done ${_day!.summary['done'] ?? 0} · '
            'Skipped ${_day!.summary['skipped'] ?? 0} · Upcoming ${_day!.summary['upcoming'] ?? 0}',
          ),
          for (final item in _day!.reminders)
            Card(
              child: Column(
                children: [
                  ListTile(
                    title: Text(item.label),
                    subtitle: Text('${item.timeUtc} UTC · ${item.status}'),
                  ),
                  Wrap(
                    children: [
                      if (item.status != 'upcoming')
                        TextButton(
                          onPressed: _busy
                              ? null
                              : () => _run(
                                  () => widget.client.markReminder(
                                    widget.profile,
                                    item.id,
                                    'done',
                                  ),
                                ),
                          child: const Text('Mark done'),
                        ),
                      if (item.status != 'upcoming')
                        TextButton(
                          onPressed: _busy
                              ? null
                              : () => _run(
                                  () => widget.client.markReminder(
                                    widget.profile,
                                    item.id,
                                    'skipped',
                                  ),
                                ),
                          child: const Text('Mark skipped'),
                        ),
                      TextButton(
                        onPressed: _busy ? null : () => _schedule(item),
                        child: const Text('Schedule one Android notice'),
                      ),
                      TextButton(
                        onPressed: _busy ? null : () => _cancelNotice(item.id),
                        child: const Text('Cancel Android notice'),
                      ),
                      TextButton(
                        onPressed: _busy ? null : () => _delete(item.id),
                        child: const Text('Delete'),
                      ),
                    ],
                  ),
                ],
              ),
            ),
        ],
        TextButton(
          onPressed: _busy ? null : () => _run(() async {}),
          child: const Text('Refresh'),
        ),
        const Text('Create a daily synthetic reminder'),
        TextField(
          controller: _label,
          autocorrect: false,
          enableSuggestions: false,
          decoration: const InputDecoration(labelText: 'Synthetic label'),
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
            'I consent to storing this synthetic reminder and my daily marks locally',
          ),
        ),
        FilledButton(
          onPressed: _busy || !_consent ? null : _create,
          child: const Text('Save reminder'),
        ),
      ],
    ),
  );
}
