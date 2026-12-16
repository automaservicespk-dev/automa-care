import 'package:material_ui/material_ui.dart';

import 'circle_client.dart';
import 'notification_client.dart';
import 'notification_page.dart';
import 'profile_client.dart';

class CirclePage extends StatefulWidget {
  const CirclePage({super.key, required this.client, this.profile});
  final CircleClient client;
  final String? profile;
  @override
  State<CirclePage> createState() => _CirclePageState();
}

class _CirclePageState extends State<CirclePage> {
  final _handle = TextEditingController(text: 'synthetic_');
  bool _consent = false;
  bool _busy = false;
  String? _error;
  String? _oneTimeCode;
  Map<String, String>? _summary;
  List<CircleShare> _shares = [];
  List<String> _events = [];
  bool get owner => widget.profile != null;

  @override
  void initState() {
    super.initState();
    _run(_refresh);
  }

  @override
  void dispose() {
    _handle.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function() action) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
      _oneTimeCode = null;
      _summary = null;
    });
    try {
      await action();
    } on ProfileRequestException catch (error) {
      if (mounted) {
        setState(() {
          _error = error.status == 401
              ? 'Session expired. Return to profiles and sign in again.'
              : error.status == 403
              ? 'Share code rejected.'
              : error.status == 409
              ? 'Duplicate invitation or share limit reached.'
              : 'The requested share is unavailable.';
        });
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

  Future<void> _refresh() async {
    final shares = owner
        ? await widget.client.owned(widget.profile!)
        : await widget.client.inbox();
    final events = owner ? <String>[] : await widget.client.notifications();
    if (mounted) {
      setState(() {
        _shares = shares;
        _events = events;
      });
    }
  }

  Future<void> _invite() => _run(() async {
    final invitation = await widget.client.invite(
      widget.profile!,
      _handle.text,
    );
    if (mounted) setState(() => _oneTimeCode = invitation.code);
    await _refresh();
  });

  Future<String?> _askCode(String action) async {
    String code = '';
    bool consent = false;
    return showDialog<String>(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, update) => AlertDialog(
          title: Text(action),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                obscureText: true,
                autocorrect: false,
                enableSuggestions: false,
                decoration: const InputDecoration(labelText: 'Share code'),
                onChanged: (value) => update(() => code = value),
              ),
              if (action == 'Accept shared summary')
                CheckboxListTile(
                  value: consent,
                  onChanged: (v) => update(() => consent = v ?? false),
                  title: const Text(
                    'I consent to receiving this synthetic profile summary',
                  ),
                ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed:
                  code.length == 43 &&
                      (action != 'Accept shared summary' || consent)
                  ? () => Navigator.pop(context, code)
                  : null,
              child: const Text('Continue'),
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _receive(CircleShare share, bool accept) async {
    final code = await _askCode(
      accept ? 'Accept shared summary' : 'View shared summary',
    );
    if (code == null || !mounted) return;
    await _run(() async {
      if (accept) {
        await widget.client.accept(share.id, code);
        await _refresh();
      } else {
        final result = await widget.client.summary(share.id, code);
        if (mounted) setState(() => _summary = result);
      }
    });
  }

  Future<void> _close(CircleShare share) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('End this share?'),
        content: const Text('The shared snapshot will become unavailable.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('End share'),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) return;
    await _run(() async {
      if (owner) {
        await widget.client.revokeShare(widget.profile!, share.id);
      } else {
        await widget.client.closeShare(share.id);
      }
      await _refresh();
    });
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: Text(owner ? 'Care Circle sharing' : 'Care Circle inbox'),
      actions: [
        IconButton(
          tooltip: 'Refresh',
          onPressed: _busy ? null : () => _run(_refresh),
          icon: const Icon(Icons.refresh),
        ),
      ],
    ),
    body: ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const Text(
          'Synthetic only. Shares contain a read-only snapshot of the profile label and age band.',
        ),
        if (_busy) const LinearProgressIndicator(),
        if (_error != null) Semantics(liveRegion: true, child: Text(_error!)),
        if (owner) ...[
          TextField(
            controller: _handle,
            autocorrect: false,
            enableSuggestions: false,
            decoration: const InputDecoration(
              labelText: 'Synthetic caregiver handle',
            ),
            onChanged: (_) => setState(() {}),
          ),
          CheckboxListTile(
            value: _consent,
            onChanged: _busy
                ? null
                : (v) => setState(() => _consent = v ?? false),
            title: const Text(
              'Consent to sharing this synthetic profile summary with this account',
            ),
          ),
          FilledButton(
            onPressed:
                !_busy &&
                    _consent &&
                    RegExp(r'^synthetic_[a-z0-9_]{1,22}$')
                        .hasMatch(_handle.text)
                ? _invite
                : null,
            child: const Text('Create invitation'),
          ),
        ],
        if (_oneTimeCode != null) ...[
          const Text(
            'This code is shown once. Share it privately with the named caregiver. It grants access only with their account.',
          ),
          SelectableText(_oneTimeCode!),
        ],
        if (_summary != null) ...[
          const Text('Shared snapshot'),
          Text('${_summary!['label']} · ${_summary!['age_band']}'),
        ],
        for (final share in _shares)
          Card(
            child: Column(
              children: [
                ListTile(
                  title: Text(share.handle),
                  subtitle: Text(share.status),
                ),
                if (share.status == 'active' &&
                    widget.client is NotificationClient)
                  TextButton(
                    onPressed: _busy
                        ? null
                        : () => Navigator.of(context).push(
                            MaterialPageRoute<void>(
                              builder: (_) => NotificationPage(
                                client: widget.client as NotificationClient,
                                profile: widget.profile,
                                share: share.id,
                              ),
                            ),
                          ),
                    child: const Text('Scheduled notices'),
                  ),
                if (!owner && share.status == 'pending')
                  TextButton(
                    onPressed: _busy ? null : () => _receive(share, true),
                    child: const Text('Accept'),
                  ),
                if (!owner && share.status == 'active')
                  TextButton(
                    onPressed: _busy ? null : () => _receive(share, false),
                    child: const Text('View summary'),
                  ),
                if (share.status == 'pending' || share.status == 'active')
                  TextButton(
                    onPressed: _busy ? null : () => _close(share),
                    child: const Text('End share'),
                  ),
              ],
            ),
          ),
        if (!owner) ...[
          Text(
            'In-app notifications',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          for (final event in _events) Text(event),
        ],
      ],
    ),
  );
}
