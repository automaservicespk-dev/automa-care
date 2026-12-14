import 'package:material_ui/material_ui.dart';

void main() => runApp(const AutomaCareApp());

class AutomaCareApp extends StatelessWidget {
  const AutomaCareApp({super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
        title: 'Automa Care',
        theme: ThemeData(colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF176B68)), useMaterial3: true),
        home: const CareHomePage(),
      );
}

class CareHomePage extends StatelessWidget {
  const CareHomePage({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Automa Care')),
        body: const Padding(
          padding: EdgeInsets.all(24),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('Your care, clearly organized', style: TextStyle(fontSize: 24, fontWeight: FontWeight.w600)),
            SizedBox(height: 12),
            Text('This development preview uses synthetic data only.'),
            SizedBox(height: 24),
            Card(child: ListTile(leading: Icon(Icons.shield_outlined), title: Text('Clinical features are disabled'), subtitle: Text('Not medical advice. No diagnosis, prescribing, or patient monitoring.'))),
          ]),
        ),
      );
}
