import 'package:material_ui/material_ui.dart';

import 'plan_client.dart';

class PlanPage extends StatefulWidget {
  const PlanPage({super.key, required this.client});
  final PlanClient client;

  @override
  State<PlanPage> createState() => _PlanPageState();
}

class _PlanPageState extends State<PlanPage> {
  late final Future<PlanAccess> _access = widget.client.planAccess();

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Plan access')),
    body: FutureBuilder<PlanAccess>(
      future: _access,
      builder: (context, snapshot) {
        if (snapshot.hasError) {
          return const Center(child: Text('Plan access is unavailable.'));
        }
        if (!snapshot.hasData) {
          return const Center(child: CircularProgressIndicator());
        }
        final access = snapshot.data!;
        return ListView(
          padding: const EdgeInsets.all(24),
          children: [
            Text(
              'Current plan · ${access.plan ?? 'Unavailable'}',
              style: Theme.of(context).textTheme.titleLarge,
            ),
            const Text('Checkout is disabled. No payment can be made here.'),
            const SizedBox(height: 16),
            const Text('Available features'),
            for (final feature in access.features)
              ListTile(title: Text(feature.replaceAll('_', ' '))),
            const Text(
              'Premium and Family benefits require separate approval and implementation.',
            ),
          ],
        );
      },
    ),
  );
}
