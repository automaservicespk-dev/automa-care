import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart';

import 'assistant_client.dart';
import 'circle_client.dart';
import 'circle_page.dart';
import 'health_map_client.dart';
import 'health_map_page.dart';
import 'assistant_page.dart';
import 'profile_client.dart';
import 'plan_client.dart';
import 'plan_page.dart';
import 'report_client.dart';
import 'report_page.dart';
import 'reminder_client.dart';
import 'reminder_page.dart';

class ProfilePage extends StatefulWidget {
  const ProfilePage({super.key, required this.client});
  final ProfileClient client;

  @override
  State<ProfilePage> createState() => _ProfilePageState();
}

class _ProfilePageState extends State<ProfilePage> {
  final _form = GlobalKey<FormState>();
  final _handle = TextEditingController(text: 'synthetic_demo');
  final _password = TextEditingController();
  final _label = TextEditingController(text: 'synthetic_profile');
  final _identifier = RegExp(r'^synthetic_[a-z0-9_]{1,22}$');
  String _age = 'unspecified';
  String? _editing;
  String? _message;
  bool _consent = false;
  bool _signedIn = false;
  bool _busy = false;
  List<CareProfile> _profiles = [];

  @override
  void dispose() {
    if (_signedIn) {
      unawaited(
        widget.client.logout().catchError((Object _) => widget.client.forget()),
      );
    }
    _handle.dispose();
    _password.dispose();
    _label.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function() action) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _message = null;
    });
    try {
      await action();
    } on ProfileRequestException catch (error) {
      if (error.status == 401 && _signedIn) {
        widget.client.forget();
        if (mounted) {
          setState(() {
            _signedIn = false;
            _profiles = [];
            _editing = null;
            _consent = false;
            _label.text = 'synthetic_profile';
            _age = 'unspecified';
            _password.clear();
          });
        }
      }
      if (mounted) {
        setState(
          () => _message = switch (error.status) {
            401 => 'Sign-in failed or the session expired.',
            409 => 'That account exists or the profile limit was reached.',
            429 => 'Too many attempts. Try again in a minute.',
            _ => 'The local request could not be completed.',
          },
        );
      }
    } catch (_) {
      if (mounted) {
        setState(
          () => _message =
              'Local server unavailable. Check the development connection.',
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _signIn(bool create) async {
    if (!_form.currentState!.validate()) return;
    final handle = _handle.text;
    final password = _password.text;
    await _run(() async {
      if (create) await widget.client.register(handle, password);
      await widget.client.login(handle, password);
      if (!mounted) {
        await widget.client.logout();
        return;
      }
      _password.clear();
      setState(() => _signedIn = true);
      final profiles = await widget.client.list();
      if (mounted) setState(() => _profiles = profiles);
    });
  }

  Future<void> _previewSignIn() async {
    final client = widget.client;
    if (client is! LoopbackProfileClient) return;
    await _run(() async {
      await client.previewLogin();
      final profiles = await client.list();
      if (mounted) setState(() {
        _signedIn = true;
        _profiles = profiles;
      });
    });
  }

  Future<void> _save() async {
    if (!_identifier.hasMatch(_label.text)) {
      setState(
        () => _message = 'Use a synthetic_ label with lowercase letters, digits or underscores.',
      );
      return;
    }
    if (_editing == null && !_consent) return;
    await _run(() async {
      await widget.client.save(_label.text, _age, id: _editing);
      final profiles = await widget.client.list();
      if (mounted) {
        setState(() {
          _profiles = profiles;
          _editing = null;
          _consent = false;
          _label.text = 'synthetic_profile';
          _age = 'unspecified';
        });
      }
    });
  }

  Future<void> _revoke(CareProfile profile) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Revoke profile consent?'),
        content: const Text(
          'This removes the local profile. The consent event remains in the audit history.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Revoke and delete'),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) return;
    await _run(() async {
      await widget.client.revoke(profile.id);
      final profiles = await widget.client.list();
      if (mounted) {
        setState(() {
          _profiles = profiles;
          _editing = null;
          _consent = false;
        });
      }
    });
  }

  Future<void> _openCircle([String? profile]) async {
    final client = widget.client;
    if (client is! CircleClient) return;
    await Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) =>
            CirclePage(client: client as CircleClient, profile: profile),
      ),
    );
    if (!mounted) return;
    await _run(() async {
      final profiles = await widget.client.list();
      if (mounted) setState(() => _profiles = profiles);
    });
  }

  Future<void> _openHealthMap(String profile) async {
    final client = widget.client;
    if (client is! HealthMapClient) return;
    await Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) =>
            HealthMapPage(client: client as HealthMapClient, profile: profile),
      ),
    );
    if (!mounted) return;
    await _run(() async {
      final profiles = await widget.client.list();
      if (mounted) setState(() => _profiles = profiles);
    });
  }

  Future<void> _openReminders(String profile) async {
    final client = widget.client;
    if (client is! ReminderClient) return;
    await Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) =>
            ReminderPage(client: client as ReminderClient, profile: profile),
      ),
    );
    if (!mounted) return;
    await _run(() async {
      final profiles = await widget.client.list();
      if (mounted) setState(() => _profiles = profiles);
    });
  }

  Future<void> _openReport(String profile) async {
    final client = widget.client;
    if (client is! ReportClient) return;
    await Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) =>
            ReportPage(client: client as ReportClient, profile: profile),
      ),
    );
    if (!mounted) return;
    await _run(() async {
      final profiles = await widget.client.list();
      if (mounted) setState(() => _profiles = profiles);
    });
  }

  Future<void> _openAssistant(String profile) async {
    final client = widget.client;
    if (client is! AssistantClient) return;
    await Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) =>
            AssistantPage(client: client as AssistantClient, profile: profile),
      ),
    );
    if (!mounted) return;
    await _run(() async {
      final profiles = await widget.client.list();
      if (mounted) setState(() => _profiles = profiles);
    });
  }

  Future<void> _signOut() => _run(() async {
    try {
      await widget.client.logout();
    } finally {
      widget.client.forget();
      if (mounted) {
        setState(() {
          _signedIn = false;
          _profiles = [];
          _editing = null;
          _consent = false;
          _password.clear();
        });
      }
    }
  });

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Local profiles')),
    body: ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const Text(
          'Synthetic development data only. Clinical features are disabled.',
        ),
        const SizedBox(height: 16),
        if (!_signedIn)
          if (kIsWeb && const bool.fromEnvironment('CARE_PREVIEW'))
            FilledButton(
              onPressed: _busy ? null : _previewSignIn,
              child: const Text('Open synthetic demonstration account'),
            ),
        if (!_signedIn)
          Form(
            key: _form,
            child: Column(
              children: [
                TextFormField(
                  controller: _handle,
                  decoration: const InputDecoration(
                    labelText: 'Synthetic account handle',
                  ),
                  autocorrect: false,
                  enableSuggestions: false,
                  validator: (v) => _identifier.hasMatch(v ?? '')
                      ? null
                      : 'Use a synthetic_ identifier',
                ),
                TextFormField(
                  controller: _password,
                  obscureText: true,
                  autocorrect: false,
                  enableSuggestions: false,
                  decoration: const InputDecoration(
                    labelText: 'Synthetic passphrase',
                  ),
                  validator: (v) =>
                      (v?.length ?? 0) >= 12 && (v?.length ?? 0) <= 128
                      ? null
                      : 'Use 12 to 128 characters',
                ),
                const SizedBox(height: 16),
                FilledButton(
                  onPressed: _busy ? null : () => _signIn(false),
                  child: const Text('Sign in'),
                ),
                TextButton(
                  onPressed: _busy ? null : () => _signIn(true),
                  child: const Text('Create account and sign in'),
                ),
              ],
            ),
          ),
        if (_signedIn) ...[
          if (widget.client is PlanClient)
            TextButton(
              onPressed: _busy
                  ? null
                  : () => Navigator.of(context).push(
                      MaterialPageRoute<void>(
                        builder: (_) =>
                            PlanPage(client: widget.client as PlanClient),
                      ),
                    ),
              child: const Text('View plan access'),
            ),
          if (widget.client is CircleClient)
            TextButton(
              onPressed: _busy ? null : () => _openCircle(),
              child: const Text('Care Circle inbox'),
            ),
          Text('Your profiles', style: Theme.of(context).textTheme.titleLarge),
          if (_profiles.isEmpty) const Text('No profiles yet.'),
          for (final profile in _profiles)
            Card(
              child: Column(
                children: [
                  ListTile(
                    title: Text(profile.label),
                    subtitle: Text(profile.ageBand),
                  ),
                  if (widget.client is CircleClient)
                    TextButton(
                      onPressed: _busy ? null : () => _openCircle(profile.id),
                      child: const Text('Manage Care Circle'),
                    ),
                  if (widget.client is HealthMapClient)
                    TextButton(
                      onPressed: _busy
                          ? null
                          : () => _openHealthMap(profile.id),
                      child: const Text('Open Health Map'),
                    ),
                  if (widget.client is ReminderClient)
                    TextButton(
                      onPressed: _busy
                          ? null
                          : () => _openReminders(profile.id),
                      child: const Text('Daily reminders and summary'),
                    ),
                  if (widget.client is ReportClient)
                    TextButton(
                      onPressed: _busy ? null : () => _openReport(profile.id),
                      child: const Text('Synthetic report scan'),
                    ),
                  if (widget.client is AssistantClient)
                    TextButton(
                      onPressed: _busy
                          ? null
                          : () => _openAssistant(profile.id),
                      child: const Text('Open MA conversations'),
                    ),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.end,
                    children: [
                      TextButton(
                        onPressed: _busy
                            ? null
                            : () => setState(() {
                                _editing = profile.id;
                                _label.text = profile.label;
                                _age = profile.ageBand;
                                _consent = false;
                              }),
                        child: const Text('Edit'),
                      ),
                      TextButton(
                        onPressed: _busy ? null : () => _revoke(profile),
                        child: const Text('Revoke'),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          const SizedBox(height: 16),
          Text(
            _editing == null
                ? 'Create synthetic profile'
                : 'Edit synthetic profile',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          TextField(
            controller: _label,
            autocorrect: false,
            enableSuggestions: false,
            decoration: const InputDecoration(labelText: 'Synthetic label'),
          ),
          DropdownButtonFormField<String>(
            key: ValueKey(_editing ?? 'new'),
            initialValue: _age,
            decoration: const InputDecoration(labelText: 'Age band'),
            items: const ['unspecified', 'child', 'adult', 'older_adult']
                .map((age) => DropdownMenuItem(value: age, child: Text(age)))
                .toList(),
            onChanged: _busy
                ? null
                : (value) => setState(() => _age = value ?? 'unspecified'),
          ),
          if (_editing == null)
            CheckboxListTile(
              value: _consent,
              onChanged: _busy
                  ? null
                  : (v) => setState(() => _consent = v ?? false),
              title: const Text(
                'I consent to storing this synthetic profile locally',
              ),
            ),
          FilledButton(
            onPressed: _busy || (_editing == null && !_consent) ? null : _save,
            child: const Text('Save profile'),
          ),
          if (_editing != null)
            TextButton(
              onPressed: _busy
                  ? null
                  : () => setState(() {
                      _editing = null;
                      _consent = false;
                      _label.text = 'synthetic_profile';
                      _age = 'unspecified';
                    }),
              child: const Text('Cancel edit'),
            ),
          TextButton(
            onPressed: _busy ? null : _signOut,
            child: const Text('Sign out'),
          ),
        ],
        if (_busy) const LinearProgressIndicator(),
        if (_message != null)
          Semantics(liveRegion: true, child: Text(_message!)),
      ],
    ),
  );
}
