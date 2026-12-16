import 'package:automa_care/health_context_client.dart';
import 'package:automa_care/health_context_page.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

class FakeContextClient implements HealthContextClient {
  Map<String, dynamic>? saved;
  @override
  Future<Map<String, dynamic>?> healthContext(String profile) async => saved;
  @override
  Future<void> createHealthContext(
    String profile,
    Map<String, dynamic> fields,
  ) async {
    saved = {'id': 'context', ...fields};
  }

  @override
  Future<void> deleteHealthContext(String profile, String id) async {
    saved = null;
  }
}

void main() {
  testWidgets('synthetic context requires consent and can be revoked', (
    tester,
  ) async {
    final client = FakeContextClient();
    await tester.pumpWidget(
      MaterialApp(
        home: HealthContextPage(client: client, profile: 'synthetic'),
      ),
    );
    await tester.pumpAndSettle();
    final consent = find.text(
      'Consent to storing and using this context across conversations',
    );
    final save = find.text('Save health context');
    await tester.scrollUntilVisible(
      consent,
      300,
      scrollable: find.byType(Scrollable).first,
    );
    expect(
      tester
          .widget<FilledButton>(
            find.widgetWithText(FilledButton, 'Save health context'),
          )
          .onPressed,
      isNull,
    );
    await tester.ensureVisible(consent);
    await tester.tap(consent);
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(
      save,
      300,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.tap(save);
    await tester.pumpAndSettle();
    expect(client.saved, isNotNull);
    final revoke = find.text('Revoke and delete context');
    await tester.ensureVisible(revoke);
    await tester.tap(revoke);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Delete'));
    await tester.pumpAndSettle();
    expect(client.saved, isNull);
  });
}
