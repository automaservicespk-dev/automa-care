import 'package:material_ui/material_ui.dart';

abstract interface class FacilityClient {
  Future<List<Map<String, dynamic>>> searchFacilities(
    String profile,
    double latitude,
    double longitude,
    double radius,
  );
}

class FacilityPage extends StatefulWidget {
  const FacilityPage({super.key, required this.client, required this.profile});
  final FacilityClient client;
  final String profile;

  @override
  State<FacilityPage> createState() => _FacilityPageState();
}

class _FacilityPageState extends State<FacilityPage> {
  final latitude = TextEditingController(text: '31.5204');
  final longitude = TextEditingController(text: '74.3587');
  final radius = TextEditingController(text: '10');
  bool consent = false;
  bool busy = false;
  String? message;
  List<Map<String, dynamic>> results = [];

  @override
  void dispose() {
    latitude.dispose();
    longitude.dispose();
    radius.dispose();
    super.dispose();
  }

  Future<void> search() async {
    final lat = double.tryParse(latitude.text);
    final lon = double.tryParse(longitude.text);
    final km = double.tryParse(radius.text);
    if (!consent ||
        lat == null ||
        lon == null ||
        km == null ||
        !lat.isFinite ||
        !lon.isFinite ||
        !km.isFinite ||
        lat.abs() > 90 ||
        lon.abs() > 180 ||
        km <= 0 ||
        km > 100) {
      setState(() => message = 'Enter valid synthetic coordinates and radius.');
      return;
    }
    setState(() {
      busy = true;
      message = null;
      results = [];
    });
    try {
      final found = await widget.client.searchFacilities(
        widget.profile,
        lat,
        lon,
        km,
      );
      if (mounted) {
        setState(() {
          results = found;
          message = found.isEmpty ? 'No synthetic facilities nearby.' : null;
        });
      }
    } catch (_) {
      if (mounted) {
        setState(
          () => message =
              'Search unavailable. Check your session and local server.',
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
    appBar: AppBar(title: const Text('Synthetic facility search')),
    body: ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const Text(
          'Fictional facilities only. Distances are straight-line estimates. No GPS or external services are used.',
        ),
        TextField(
          controller: latitude,
          decoration: const InputDecoration(labelText: 'Synthetic latitude'),
        ),
        TextField(
          controller: longitude,
          decoration: const InputDecoration(labelText: 'Synthetic longitude'),
        ),
        TextField(
          controller: radius,
          decoration: const InputDecoration(
            labelText: 'Radius in km, up to 100',
          ),
        ),
        CheckboxListTile(
          value: consent,
          onChanged: busy ? null : (v) => setState(() => consent = v ?? false),
          title: const Text('Use these synthetic coordinates for this search'),
        ),
        FilledButton(
          onPressed: busy || !consent ? null : search,
          child: const Text('Search locally'),
        ),
        if (message != null) Text(message!),
        for (final item in results)
          ListTile(
            title: Text(item['label'].toString()),
            subtitle: Text('${item['kind']} · ${item['distance_km']} km'),
          ),
      ],
    ),
  );
}
