import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart';

import 'demo_client.dart';
import 'profile_client.dart';
import 'profile_page.dart';

void main() => runApp(const AutomaCareApp());

class AutomaCareApp extends StatelessWidget {
  const AutomaCareApp({super.key, this.demoClient, this.profileClient});
  final DemoClient? demoClient;
  final ProfileClient? profileClient;

  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'Automa Care',
    theme: ThemeData(
      colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF176B68)),
      useMaterial3: true,
    ),
    darkTheme: ThemeData(
      colorScheme: ColorScheme.fromSeed(
        seedColor: const Color(0xFF176B68),
        brightness: Brightness.dark,
      ),
      useMaterial3: true,
    ),
    home: CareHomePage(
      profileClient:
          profileClient ??
          (kDebugMode && const bool.fromEnvironment('CARE_PROFILES')
              ? LoopbackProfileClient()
              : null),
      client:
          demoClient ??
          (kDebugMode && const bool.fromEnvironment('CARE_DEMO')
              ? LoopbackDemoClient()
              : null),
    ),
  );
}

class CareWelcomeCard extends StatelessWidget {
  const CareWelcomeCard({super.key});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final colors = theme.colorScheme;
    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: colors.primaryContainer,
        borderRadius: BorderRadius.circular(24),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          ExcludeSemantics(
            child: Icon(
              Icons.health_and_safety_outlined,
              size: 36,
              color: colors.onPrimaryContainer,
            ),
          ),
          const SizedBox(height: 12),
          Semantics(
            header: true,
            child: Text(
              'Your care, clearly organized',
              style: theme.textTheme.headlineSmall?.copyWith(
                color: colors.onPrimaryContainer,
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
          const SizedBox(height: 8),
          Text(
            'This development preview uses synthetic data only.',
            style: theme.textTheme.bodyLarge?.copyWith(
              color: colors.onPrimaryContainer,
            ),
          ),
        ],
      ),
    );
  }
}

class CareHomePage extends StatefulWidget {
  const CareHomePage({super.key, this.client, this.profileClient});
  final DemoClient? client;
  final ProfileClient? profileClient;

  @override
  State<CareHomePage> createState() => _CareHomePageState();
}

class _CareHomePageState extends State<CareHomePage> {
  bool _consent = false;
  bool _busy = false;
  String? _error;
  DemoWorkspace? _workspace;

  Future<void> _run(Future<void> Function() action) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await action();
    } catch (_) {
      if (mounted) {
        setState(
          () => _error = 'Local demo unavailable. Check the development server or end the session.',
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _start() => _run(() async {
    final workspace = await widget.client!.start();
    if (mounted) setState(() => _workspace = workspace);
  });

  Future<void> _add(DemoEvent event) => _run(() async {
    final workspace = await widget.client!.add(event);
    if (mounted) setState(() => _workspace = workspace);
  });

  Future<void> _end() => _run(() async {
    try {
      await widget.client!.close();
    } finally {
      if (mounted) {
        setState(() {
          _workspace = null;
          _consent = false;
        });
      }
    }
  });

  @override
  Widget build(BuildContext context) {
    final workspace = _workspace;
    return Scaffold(
      appBar: AppBar(title: const Text('Automa Care')),
      body: ListView(
        padding: EdgeInsets.symmetric(
          horizontal: ((MediaQuery.sizeOf(context).width - 760) / 2).clamp(
            24.0,
            double.infinity,
          ),
          vertical: 24,
        ),
        children: [
          const CareWelcomeCard(),
          const SizedBox(height: 24),
          const Card(
            child: ListTile(
              leading: Icon(Icons.shield_outlined),
              title: Text('Clinical features are disabled'),
              subtitle: Text(
                'Not medical advice. No diagnosis, prescribing, or patient monitoring.',
              ),
            ),
          ),
          if (widget.profileClient != null)
            FilledButton(
              onPressed: () => Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => ProfilePage(client: widget.profileClient!),
                ),
              ),
              child: const Text('Local synthetic profiles'),
            ),
          if (widget.client == null)
            const Text('Local synthetic workspace is disabled.'),
          if (widget.client != null && workspace == null) ...[
            CheckboxListTile(
              value: _consent,
              onChanged: _busy
                  ? null
                  : (v) => setState(() => _consent = v ?? false),
              title: const Text('I will use synthetic examples only'),
            ),
            FilledButton(
              onPressed: _consent && !_busy ? _start : null,
              child: const Text('Start local demo'),
            ),
          ],
          if (workspace != null) ...[
            Text(
              workspace.profile,
              style: Theme.of(context).textTheme.titleLarge,
            ),
            const Text('Timeline · temporary local session'),
            if (workspace.events.isEmpty) const Text('No events yet.'),
            for (final entry in workspace.events.reversed)
              ListTile(
                title: Text(entry.kind.label),
                subtitle: Text(entry.recordedAt.toLocal().toString()),
              ),
            for (final event in DemoEvent.values)
              OutlinedButton(
                onPressed: _busy ? null : () => _add(event),
                child: Text('Add ${event.label}'),
              ),
            TextButton(
              onPressed: _busy ? null : _end,
              child: const Text('End and clear session'),
            ),
          ],
          if (_busy) const LinearProgressIndicator(),
          if (_error != null) Semantics(liveRegion: true, child: Text(_error!)),
        ],
      ),
    );
  }
}
