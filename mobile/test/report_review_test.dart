import 'dart:typed_data';

import 'package:automa_care/report_client.dart';
import 'package:automa_care/report_page.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

class ReviewClient implements ReportClient, ReportHistoryClient {
  int saves = 0;
  final items = <Map<String, dynamic>>[];
  @override
  Future<ReportScan> scan(String profile, Uint8List png) async =>
      const ReportScan(
        'SYNTHETIC AUTOMA CARE',
        [],
        'Synthetic only',
        ticket: 'ticket',
        fields: {
          'test': 'Example',
          'result': '42',
          'units': 'example',
          'reference_range': '',
        },
      );
  @override
  Future<void> saveReport(
    String profile,
    String ticket,
    Map<String, String> fields,
  ) async {
    saves++;
    items.add({
      'id': 'report',
      'created_at': 'today',
      'fields': Map.of(fields),
      'summary': {
        'text': 'Synthetic summary',
        'sources': [
          {'url': 'https://medlineplus.gov/'},
        ],
      },
    });
  }

  @override
  Future<List<Map<String, dynamic>>> reportHistory(String profile) async =>
      List.of(items);
  @override
  Future<void> deleteReport(String profile, String id) async =>
      items.removeWhere((e) => e['id'] == id);
}

void main() {
  testWidgets('review and consent precede saving synthetic reports', (
    tester,
  ) async {
    final client = ReviewClient();
    await tester.pumpWidget(
      MaterialApp(
        home: ReportPage(
          client: client,
          profile: 'synthetic',
          makeImage: () async => Uint8List.fromList([1]),
        ),
      ),
    );
    final initialConsent = find.text(
      'I consent to processing this synthetic example',
    );
    await tester.ensureVisible(initialConsent);
    await tester.tap(initialConsent);
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Scan synthetic example'));
    await tester.tap(find.text('Scan synthetic example'));
    await tester.pumpAndSettle();
    final save = find.text('Save reviewed report');
    await tester.scrollUntilVisible(
      save,
      300,
      scrollable: find.byType(Scrollable).first,
    );
    expect(
      tester
          .widget<FilledButton>(
            find.widgetWithText(FilledButton, 'Save reviewed report'),
          )
          .onPressed,
      isNull,
    );
    final consent = find.text(
      'I verified these synthetic fields and consent to encrypted local storage',
    );
    await tester.scrollUntilVisible(
      consent,
      300,
      scrollable: find.byType(Scrollable).first,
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
    expect(client.saves, 1);
    expect(find.text('Example: 42'), findsOneWidget);
  });
}
