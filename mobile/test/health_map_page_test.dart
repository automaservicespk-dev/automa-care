import 'package:automa_care/health_map_client.dart';
import 'package:automa_care/health_map_page.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

class FakeMap implements HealthMapClient {
  List<HealthMapEntry> entries = [];
  @override
  Future<List<HealthMapEntry>> healthMap(String profile) async =>
      List.of(entries);
  @override
  Future<void> createAppointment(
    String profile,
    String label,
    String day,
    String timeUtc,
  ) async {
    entries.add(
      HealthMapEntry('id', 'appointment', label, day, timeUtc, 'planned'),
    );
  }

  @override
  Future<void> cancelAppointment(String profile, String id) async {
    final e = entries.single;
    entries = [
      HealthMapEntry(e.id, e.kind, e.label, e.day, e.timeUtc, 'cancelled'),
    ];
  }

  @override
  Future<void> deleteAppointment(String profile, String id) async =>
      entries.clear();
}

void main() {
  testWidgets('appointment notes require consent and can be cancelled', (
    tester,
  ) async {
    final client = FakeMap();
    await tester.pumpWidget(
      MaterialApp(
        home: HealthMapPage(client: client, profile: 'profile'),
      ),
    );
    await tester.pumpAndSettle();
    final save = find.widgetWithText(FilledButton, 'Save appointment note');
    expect(tester.widget<FilledButton>(save).onPressed, isNull);
    final consent = find.text(
      'I consent to storing this synthetic appointment note locally',
    );
    await tester.ensureVisible(consent);
    await tester.tap(consent);
    await tester.pumpAndSettle();
    await tester.ensureVisible(save);
    await tester.tap(save);
    await tester.pumpAndSettle();
    expect(client.entries.single.status, 'planned');
    final cancel = find.text('Cancel note');
    await tester.ensureVisible(cancel);
    await tester.tap(cancel);
    await tester.pumpAndSettle();
    expect(client.entries.single.status, 'cancelled');
  });
}
