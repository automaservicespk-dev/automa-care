import 'dart:async';

import 'package:material_ui/material_ui.dart';

import 'notification_client.dart';

class NotificationPage extends StatefulWidget {
  const NotificationPage({
    super.key,
    required this.client,
    this.profile,
    this.share,
  });
  final NotificationClient client;
  final String? profile, share;
  @override
  State<NotificationPage> createState() => _NotificationPageState();
}

class _NotificationPageState extends State<NotificationPage>
    with WidgetsBindingObserver {
  final _time = TextEditingController(text: '20:00');
  Timer? _timer;
  Map<String, dynamic>? _settings;
  List<Map<String, dynamic>> _events = [];
  bool _consent = false, _busy = false;
  String? _error;
  bool get recipient => widget.share != null && widget.profile == null;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _refresh();
    _start();
  }

  void _start() {
    _timer?.cancel();
    _timer = Timer.periodic(const Duration(seconds: 30), (_) => _refresh());
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      _refresh();
      _start();
    } else {
      _timer?.cancel();
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    WidgetsBinding.instance.removeObserver(this);
    _time.dispose();
    super.dispose();
  }

  Future<void> _run(
    Future<void> Function() action, {
    bool resetConsent = true,
  }) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await action();
      final settings = await widget.client.notificationSettings(
        widget.profile,
        widget.share,
      );
      final events = widget.share != null && !recipient
          ? <Map<String, dynamic>>[]
          : await widget.client.notificationEvents(widget.profile);
      if (mounted) {
        setState(() {
          if (_settings == null && settings != null && !recipient) {
            _time.text =
                settings[widget.share == null ? 'summary_time_utc' : 'time_utc']
                    as String;
          }
          _settings = settings;
          _events = recipient
              ? events
                    .where(
                      (e) => (e['id'] as String).startsWith('${widget.share}:'),
                    )
                    .toList()
              : events;
        });
      }
    } catch (_) {
      if (mounted) {
        setState(() => _error = 'Local notifications could not be updated.');
      }
    } finally {
      if (mounted) {
        setState(() {
          _busy = false;
          if (resetConsent) _consent = false;
        });
      }
    }
  }

  Future<void> _refresh() => _run(() async {}, resetConsent: false);
  Future<void> _enable() async {
    if (!_consent) return;
    if (!recipient &&
        !RegExp(r'^(?:[01][0-9]|2[0-3]):[0-5][0-9]$').hasMatch(_time.text)) {
      setState(() => _error = 'Enter a UTC time such as 20:00.');
      return;
    }
    await _run(
      () => widget.client.enableNotifications(
        widget.profile,
        widget.share,
        _time.text,
      ),
    );
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Scheduled in-app notices')),
    body: ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const Text(
          'Synthetic notices appear while this screen is open. Background delivery is unavailable. Times use UTC.',
        ),
        if (_busy) const LinearProgressIndicator(),
        if (_error != null) Semantics(liveRegion: true, child: Text(_error!)),
        if (recipient && _settings == null)
          const Text('The owner has not enabled a schedule.'),
        if (recipient && _settings != null)
          Text('Owner schedule: ${_settings!['time_utc']} UTC'),
        if (!recipient)
          TextField(
            controller: _time,
            onChanged: (_) => setState(() => _consent = false),
            decoration: const InputDecoration(labelText: 'Daily time UTC'),
          ),
        if (!recipient || _settings != null) ...[
          CheckboxListTile(
            value: _consent,
            onChanged: _busy
                ? null
                : (v) => setState(() => _consent = v ?? false),
            title: const Text('Consent to these synthetic in-app notices'),
          ),
          FilledButton(
            onPressed: _consent && !_busy ? _enable : null,
            child: const Text('Enable notices'),
          ),
        ],
        TextButton(
          onPressed: _settings != null && !_busy
              ? () => _run(
                  () => widget.client.disableNotifications(
                    widget.profile,
                    widget.share,
                  ),
                )
              : null,
          child: const Text('Revoke notices'),
        ),
        TextButton(
          onPressed: _busy ? null : _refresh,
          child: const Text('Refresh'),
        ),
        for (final event in _events)
          ListTile(
            title: Text(event['text'] as String),
            trailing: TextButton(
              onPressed: _busy
                  ? null
                  : () => _run(
                      () => widget.client.acknowledgeNotification(
                        widget.profile,
                        event['id'] as String,
                      ),
                    ),
              child: const Text('Dismiss'),
            ),
          ),
      ],
    ),
  );
}
