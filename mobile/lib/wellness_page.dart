import 'package:material_ui/material_ui.dart';

import 'wellness_client.dart';

class WellnessPage extends StatefulWidget {
  const WellnessPage({super.key, required this.client, required this.profile});
  final WellnessClient client;
  final String profile;
  @override
  State<WellnessPage> createState() => _WellnessPageState();
}

class _WellnessPageState extends State<WellnessPage> {
  String energy = 'unspecified', mood = 'unspecified', sleep = 'unspecified';
  bool consent = false, busy = false;
  String? error;
  Map<String, dynamic>? today;
  List<Map<String, dynamic>> history = [];
  @override
  void initState() {
    super.initState();
    run(() async {});
  }

  Future<void> run(Future<void> Function() action) async {
    if (busy) return;
    setState(() {
      busy = true;
      error = null;
    });
    try {
      await action();
      final summary = await widget.client.wellnessToday(widget.profile);
      final entries = await widget.client.wellnessHistory(widget.profile);
      if (mounted) {
        setState(() {
          today = summary;
          history = entries;
        });
      }
    } catch (_) {
      if (mounted) {
        setState(() => error = 'Could not update local wellness notes.');
      }
    } finally {
      if (mounted) {
        setState(() {
          busy = false;
          consent = false;
        });
      }
    }
  }

  Future<void> older() async {
    if (busy || history.isEmpty) return;
    setState(() {
      busy = true;
      error = null;
    });
    try {
      final entries = await widget.client.wellnessHistory(
        widget.profile,
        before: history.last['day_utc'] as String,
      );
      if (mounted) setState(() => history.addAll(entries));
    } catch (_) {
      if (mounted) setState(() => error = 'Could not load older check-ins.');
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Widget picker(
    String label,
    String value,
    List<String> options,
    ValueChanged<String?> change,
  ) => ListTile(
    title: Text(label),
    trailing: DropdownButton<String>(
      value: value,
      items: options
          .map((v) => DropdownMenuItem(value: v, child: Text(v)))
          .toList(),
      onChanged: busy ? null : change,
    ),
  );
  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Synthetic wellness summary')),
    body: ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const Text(
          'Self-reported synthetic check-ins only. These notes are not clinical assessments. Days use UTC.',
        ),
        if (busy) const LinearProgressIndicator(),
        if (error != null) Semantics(liveRegion: true, child: Text(error!)),
        if (today != null) ...[
          Text('Today · ${today!['day_utc']}'),
          Text('Reminder counts: ${today!['reminder_counts']}'),
          if (today!['checkin'] != null)
            Text('Saved check-in: ${today!['checkin']}'),
        ],
        picker(
          'Energy',
          energy,
          ['low', 'medium', 'high', 'unspecified'],
          (v) => setState(() {
            energy = v!;
            consent = false;
          }),
        ),
        picker(
          'Mood',
          mood,
          ['low', 'steady', 'good', 'unspecified'],
          (v) => setState(() {
            mood = v!;
            consent = false;
          }),
        ),
        picker(
          'Sleep',
          sleep,
          ['short', 'usual', 'long', 'unspecified'],
          (v) => setState(() {
            sleep = v!;
            consent = false;
          }),
        ),
        CheckboxListTile(
          value: consent,
          onChanged: busy ? null : (v) => setState(() => consent = v ?? false),
          title: const Text(
            'Consent to saving this synthetic check-in locally',
          ),
        ),
        FilledButton(
          onPressed: consent && !busy
              ? () => run(
                  () => widget.client.saveWellness(
                    widget.profile,
                    energy,
                    mood,
                    sleep,
                  ),
                )
              : null,
          child: const Text('Save today'),
        ),
        const Text('Recent check-ins'),
        for (final item in history)
          ListTile(
            title: Text(item['day_utc'] as String),
            subtitle: Text(
              'Energy ${item['energy']} · Mood ${item['mood']} · Sleep ${item['sleep']}',
            ),
            trailing: IconButton(
              tooltip: 'Delete check-in',
              onPressed: busy
                  ? null
                  : () async {
                      final confirmed = await showDialog<bool>(
                        context: context,
                        builder: (context) => AlertDialog(
                          title: const Text('Delete this check-in?'),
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
                      if (confirmed == true && mounted) {
                        await run(
                          () => widget.client.deleteWellness(
                            widget.profile,
                            item['day_utc'] as String,
                          ),
                        );
                      }
                    },
              icon: const Icon(Icons.delete_outline),
            ),
          ),
        if (history.length >= 30)
          TextButton(
            onPressed: busy ? null : older,
            child: const Text('Load older check-ins'),
          ),
      ],
    ),
  );
}
