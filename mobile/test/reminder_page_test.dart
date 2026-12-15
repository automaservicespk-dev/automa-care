import 'package:automa_care/reminder_client.dart';
import 'package:automa_care/reminder_page.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

class FakeReminders implements ReminderClient {
  List<CareReminder> items = [];

  @override
  Future<ReminderDay> reminderDay(String profile) async =>
      ReminderDay('2026-12-15', List.of(items), {
        for (final status in ['due', 'done', 'skipped', 'upcoming'])
          status: items.where((item) => item.status == status).length,
      });

  @override
  Future<void> createReminder(
    String profile,
    String label,
    String timeUtc,
  ) async {
    items.add(CareReminder('id', label, timeUtc, 'due'));
  }

  @override
  Future<void> markReminder(String profile, String id, String status) async {
    final item = items.single;
    items = [CareReminder(id, item.label, item.timeUtc, status)];
  }

  @override
  Future<void> deleteReminder(String profile, String id) async => items.clear();
}

void main() {
  testWidgets('consent gates creation and daily marks update summary', (
    tester,
  ) async {
    final client = FakeReminders();
    await tester.pumpWidget(
      MaterialApp(
        home: ReminderPage(client: client, profile: 'profile'),
      ),
    );
    await tester.pumpAndSettle();
    final save = find.widgetWithText(FilledButton, 'Save reminder');
    expect(tester.widget<FilledButton>(save).onPressed, isNull);
    final consent = find.text(
      'I consent to storing this synthetic reminder and my daily marks locally',
    );
    await tester.ensureVisible(consent);
    await tester.tap(consent);
    await tester.pumpAndSettle();
    await tester.ensureVisible(save);
    await tester.tap(save);
    await tester.pumpAndSettle();
    expect(client.items.length, 1);
    final done = find.text('Mark done');
    await tester.ensureVisible(done);
    await tester.tap(done);
    await tester.pumpAndSettle();
    expect(client.items.single.status, 'done');
    expect(find.textContaining('Done 1'), findsOneWidget);
  });
}
