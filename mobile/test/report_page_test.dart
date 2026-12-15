import 'dart:typed_data';

import 'package:automa_care/report_client.dart';
import 'package:automa_care/report_page.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

class FakeReportClient implements ReportClient {
  int calls = 0;
  @override
  Future<ReportScan> scan(String profile, Uint8List png) async {
    calls++;
    return const ReportScan('SYNTHETIC AUTOMA CARE', [
      'A result is a printed value.',
    ], 'Synthetic only');
  }
}

void main() {
  testWidgets('synthetic report requires consent and displays the extraction', (
    tester,
  ) async {
    final client = FakeReportClient();
    await tester.pumpWidget(
      MaterialApp(
        home: ReportPage(
          client: client,
          profile: 'synthetic-profile',
          makeImage: () async => Uint8List.fromList([1, 2]),
        ),
      ),
    );
    final button = find.widgetWithText(FilledButton, 'Scan synthetic example');
    expect(tester.widget<FilledButton>(button).onPressed, isNull);
    await tester.tap(
      find.text('I consent to processing this synthetic example'),
    );
    await tester.pumpAndSettle();
    await tester.tap(button);
    await tester.pumpAndSettle();
    expect(client.calls, 1);
    expect(find.text('SYNTHETIC AUTOMA CARE'), findsOneWidget);
    expect(tester.widget<FilledButton>(button).onPressed, isNull);
  });

  testWidgets('generated report has PNG signature', (tester) async {
    final png = await tester.runAsync(syntheticReportImage);
    expect(png!.take(8).toList(), [137, 80, 78, 71, 13, 10, 26, 10]);
  });
}
