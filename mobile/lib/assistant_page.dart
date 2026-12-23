import 'package:material_ui/material_ui.dart';

import 'assistant_client.dart';
import 'health_context_client.dart';
import 'health_context_page.dart';
import 'profile_client.dart';

class AssistantPage extends StatefulWidget {
  const AssistantPage({super.key, required this.client, required this.profile});
  final AssistantClient client;
  final String profile;

  @override
  State<AssistantPage> createState() => _AssistantPageState();
}

class _AssistantPageState extends State<AssistantPage> {
  final _title = TextEditingController(text: 'synthetic_visit');
  final _message = TextEditingController(text: 'Synthetic: ');
  final _memory = TextEditingController(text: 'Synthetic: ');
  String _topic = 'general';
  String _memoryTopic = 'general';
  bool _useReports = false;
  bool _threadConsent = false;
  bool _memoryConsent = false;
  bool _busy = false;
  bool _expired = false;
  String? _error;
  MaThread? _selected;
  final _composerKey = GlobalKey();
  List<MaThread> _threads = [];
  List<MaMessage> _messages = [];
  List<MaMemory> _memories = [];
  List<MaMemory> _context = [];
  String get profile => widget.profile;

  @override
  void initState() {
    super.initState();
    _run(_refresh);
  }

  @override
  void dispose() {
    _title.dispose();
    _message.dispose();
    _memory.dispose();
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
    } on EmergencyNoticeException {
      if (mounted) {
        setState(
          () => _error = 'If this may be an emergency, contact local emergency services now. This message was not saved.',
        );
      }
    } on ProfileRequestException catch (error) {
      if (mounted) {
        setState(() {
          _expired = error.status == 401;
          if (_expired) {
            _threads = [];
            _messages = [];
            _memories = [];
            _context = [];
            _selected = null;
            _title.text = 'synthetic_visit';
            _message.text = 'Synthetic: ';
            _memory.text = 'Synthetic: ';
            _threadConsent = false;
            _memoryConsent = false;
          }
          _error = _expired
              ? 'Session expired. Return to profiles and sign in again.'
              : error.status == 429
              ? 'The daily local response limit has been reached.'
              : 'The local request could not be completed.';
        });
      }
    } catch (_) {
      if (mounted) setState(() => _error = 'Local server unavailable.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _refresh() async {
    final threads = await widget.client.threads(profile);
    final memories = await widget.client.memories(profile);
    final selected = _selected;
    final messages = selected == null
        ? <MaMessage>[]
        : await widget.client.messages(profile, selected.id);
    final context = selected == null
        ? <MaMemory>[]
        : await widget.client.context(profile, selected.id);
    if (mounted) {
      setState(() {
        _threads = threads;
        _memories = memories;
        _messages = messages;
        _context = context;
      });
    }
  }

  Future<void> _select(MaThread thread) => _run(() async {
    setState(() {
      _selected = thread;
      _useReports = false;
      _message.text = 'Synthetic: ';
      _messages = [];
      _context = [];
    });
    await _refresh();
  });

  Future<void> _create() => _run(() async {
    final existing = _threads.map((thread) => thread.id).toSet();
    await widget.client.createThread(profile, _title.text, _topic);
    final threads = await widget.client.threads(profile);
    if (!mounted) return;
    final created = threads.where((thread) => !existing.contains(thread.id)).firstOrNull;
    setState(() {
      _threadConsent = false;
      _threads = threads;
      if (created != null) {
        _selected = created;
        _messages = [];
        _context = [];
        _message.text = 'Synthetic: ';
        _useReports = false;
      }
    });
    await _refresh();
    if (mounted && created != null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Conversation created. You can now send a message.')),
      );
      WidgetsBinding.instance.addPostFrameCallback((_) {
        final target = _composerKey.currentContext;
        if (target != null) Scrollable.ensureVisible(target, duration: const Duration(milliseconds: 250));
      });
    }
  });

  Future<void> _send() => _run(() async {
    final useReports = _useReports;
    if (mounted) setState(() => _useReports = false);
    if (useReports && widget.client is ReportAwareAssistantClient) {
      await (widget.client as ReportAwareAssistantClient)
          .sendWithReviewedReports(profile, _selected!.id, _message.text);
    } else {
      await widget.client.send(profile, _selected!.id, _message.text);
    }
    if (mounted) _message.text = 'Synthetic: ';
    await _refresh();
  });

  Future<void> _addMemory() => _run(() async {
    await widget.client.addMemory(profile, _memoryTopic, _memory.text);
    if (mounted) {
      setState(() {
        _memoryConsent = false;
        _memory.text = 'Synthetic: ';
      });
    }
    await _refresh();
  });

  Future<void> _delete(String label, Future<void> Function() action) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text('Delete $label?'),
        content: const Text(
          'The local content will be removed. Consent audit metadata remains.',
        ),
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
    if (confirmed != true || !mounted) return;
    await _run(() async {
      await action();
      await _refresh();
    });
  }

  bool _validText(String value) =>
      value.startsWith('Synthetic: ') &&
      value.length >= 12 &&
      value.length <= 500 &&
      value.substring(11).trim().isNotEmpty;

  Widget _topicPicker(String value, ValueChanged<String?> change) =>
      DropdownButton<String>(
        value: value,
        isExpanded: true,
        onChanged: _busy || _expired ? null : change,
        items: maTopics
            .map((t) => DropdownMenuItem(value: t, child: Text(t)))
            .toList(),
      );

  @override
  Widget build(BuildContext context) {
    final enabled = !_busy && !_expired;
    return Scaffold(
      appBar: AppBar(
        title: const Text('MA · synthetic workspace'),
        actions: [
          if (widget.client is HealthContextClient)
            IconButton(
              tooltip: 'Manage health context',
              icon: const Icon(Icons.health_and_safety_outlined),
              onPressed: enabled
                  ? () async {
                      await Navigator.of(context).push(
                        MaterialPageRoute<void>(
                          builder: (_) => HealthContextPage(
                            client: widget.client as HealthContextClient,
                            profile: profile,
                          ),
                        ),
                      );
                      if (mounted) await _run(_refresh);
                    }
                  : null,
            ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.all(24),
        children: [
          const Text(
            'Local synthetic examples only. MA cannot diagnose, prescribe or change treatment. '
            'For a possible emergency, contact local emergency services now.',
          ),
          if (_busy) const LinearProgressIndicator(),
          if (_error != null) Semantics(liveRegion: true, child: Text(_error!)),
          const SizedBox(height: 16),
          Text('Conversations', style: Theme.of(context).textTheme.titleLarge),
          for (final thread in _threads)
            ListTile(
              title: Text(thread.title),
              subtitle: Text(thread.topic),
              selected: _selected?.id == thread.id,
              onTap: enabled ? () => _select(thread) : null,
            ),
          TextField(
            controller: _title,
            onChanged: (_) => setState(() {}),
            decoration: const InputDecoration(
              labelText: 'Synthetic thread title',
            ),
          ),
          _topicPicker(_topic, (v) => setState(() => _topic = v!)),
          CheckboxListTile(
            value: _threadConsent,
            onChanged: enabled
                ? (v) => setState(() => _threadConsent = v ?? false)
                : null,
            title: const Text(
              'Consent to storing this synthetic conversation locally',
            ),
          ),
          FilledButton(
            onPressed:
                enabled &&
                    _threadConsent &&
                    RegExp(r'^synthetic_[a-z0-9_]{1,32}$').hasMatch(_title.text)
                ? _create
                : null,
            child: const Text('Create conversation'),
          ),
          if (_selected != null) ...[
            const SizedBox(height: 16),
            Text(
              _selected!.title,
              key: _composerKey,
              style: Theme.of(context).textTheme.titleMedium,
            ),
            for (final message in _messages)
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        message.role,
                        style: Theme.of(context).textTheme.titleSmall,
                      ),
                      if (message.provider != null)
                        Text('Response source: ${message.provider}'),
                      Text(message.text),
                      for (final reference in message.references) ...[
                        const SizedBox(height: 8),
                        Text(
                          reference.title,
                          style: const TextStyle(fontWeight: FontWeight.bold),
                        ),
                        Text(reference.summary),
                        SelectableText(reference.url),
                      ],
                    ],
                  ),
                ),
              ),
            if (_context.isNotEmpty) ...[
              const Text('Consented context for this topic'),
              for (final memory in _context) Text(memory.text),
            ],
            TextField(
              controller: _message,
              maxLength: 500,
              decoration: const InputDecoration(labelText: 'Synthetic message'),
              onChanged: (_) => setState(() {}),
            ),
            if (widget.client is ReportAwareAssistantClient)
              CheckboxListTile(
                value: _useReports,
                onChanged: enabled
                    ? (value) => setState(() => _useReports = value ?? false)
                    : null,
                title: const Text(
                  'Use reviewed synthetic report presence for this message',
                ),
              ),
            FilledButton(
              onPressed: enabled && _validText(_message.text) ? _send : null,
              child: const Text('Send'),
            ),
            TextButton(
              onPressed: enabled
                  ? () {
                      final id = _selected!.id;
                      _delete('conversation', () async {
                        await widget.client.deleteThread(profile, id);
                        if (mounted) setState(() => _selected = null);
                      });
                    }
                  : null,
              child: const Text('Delete conversation'),
            ),
          ],
          const SizedBox(height: 16),
          Text(
            'Long-term memory',
            style: Theme.of(context).textTheme.titleLarge,
          ),
          const Text(
            'Only notes you explicitly add are retained for the matching topic.',
          ),
          for (final memory in _memories)
            ListTile(
              title: Text(memory.text),
              subtitle: Text(memory.topic),
              trailing: IconButton(
                tooltip: 'Delete memory',
                icon: const Icon(Icons.delete_outline),
                onPressed: enabled
                    ? () => _delete(
                        'memory',
                        () => widget.client.deleteMemory(profile, memory.id),
                      )
                    : null,
              ),
            ),
          _topicPicker(_memoryTopic, (v) => setState(() => _memoryTopic = v!)),
          TextField(
            controller: _memory,
            maxLength: 500,
            decoration: const InputDecoration(labelText: 'Synthetic memory'),
            onChanged: (_) => setState(() {}),
          ),
          CheckboxListTile(
            value: _memoryConsent,
            onChanged: enabled
                ? (v) => setState(() => _memoryConsent = v ?? false)
                : null,
            title: const Text(
              'Consent to storing this synthetic memory locally',
            ),
          ),
          FilledButton(
            onPressed: enabled && _memoryConsent && _validText(_memory.text)
                ? _addMemory
                : null,
            child: const Text('Save memory'),
          ),
        ],
      ),
    );
  }
}
