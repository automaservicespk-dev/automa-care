import 'package:material_ui/material_ui.dart';

abstract interface class FacilityClient {
  Future<List<Map<String, dynamic>>> searchPublicFacilities(String city);
}

class FacilityPage extends StatefulWidget {
  const FacilityPage({super.key, required this.client});
  final FacilityClient client;
  @override
  State<FacilityPage> createState() => _FacilityPageState();
}

class _FacilityPageState extends State<FacilityPage> {
  bool consent = false;
  String city = 'Lahore';
  bool busy = false;
  String? error;
  List<Map<String, dynamic>> results = [];

  Future<void> search() async {
    if (!consent || busy) return;
    setState(() {
      busy = true;
      error = null;
      results = [];
    });
    try {
      final found = await widget.client.searchPublicFacilities(city);
      if (mounted) setState(() => results = found);
    } catch (_) {
      if (mounted) {
        setState(
          () => error = 'Directory unavailable. Check the local server.',
        );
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

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Public facility directory')),
    body: ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const Text(
          'Coverage is limited. Listings do not confirm current availability. No GPS is used.',
        ),
        DropdownButton<String>(
          value: city,
          items: [
            for (final name in ['Lahore', 'Rawalpindi', 'Faisalabad', 'Multan'])
              DropdownMenuItem(value: name, child: Text(name)),
          ],
          onChanged: busy
              ? null
              : (v) => setState(() {
                  city = v!;
                  consent = false;
                  results = [];
                }),
        ),
        CheckboxListTile(
          value: consent,
          onChanged: busy ? null : (v) => setState(() => consent = v ?? false),
          title: Text('Use $city for this local search'),
        ),
        FilledButton(
          onPressed: busy || !consent ? null : search,
          child: const Text('Search directory'),
        ),
        if (error != null) Text(error!),
        for (final item in results)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    item['label'].toString(),
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  Text('${item['city']} · ${item['status']}'),
                  Text('Source checked ${item['source_checked']}'),
                  SelectableText(item['source_url'].toString()),
                ],
              ),
            ),
          ),
      ],
    ),
  );
}
