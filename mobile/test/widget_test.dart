import 'package:flutter_test/flutter_test.dart';
import 'package:automa_care/demo_client.dart';
import 'package:automa_care/main.dart';

class FakeDemoClient implements DemoClient {
  final events = <DemoEntry>[];
  bool closed = false;

  @override
  Future<DemoWorkspace> start() async =>
      DemoWorkspace('Synthetic profile A', List.of(events));

  @override
  Future<DemoWorkspace> add(DemoEvent event) async {
    events.add(DemoEntry('test-id', event, DateTime.utc(2026, 1, 1)));
    return DemoWorkspace('Synthetic profile A', List.of(events));
  }

  @override
  Future<void> close() async {
    closed = true;
    events.clear();
  }
}

void main() {
  testWidgets('default preview keeps clinical features disabled', (
    tester,
  ) async {
    await tester.pumpWidget(const AutomaCareApp());
    expect(find.text('Automa Care'), findsOneWidget);
    expect(find.text('Clinical features are disabled'), findsOneWidget);
    expect(find.text('Local synthetic workspace is disabled.'), findsOneWidget);
  });

  testWidgets('consent, timeline and session end', (tester) async {
    final client = FakeDemoClient();
    await tester.pumpWidget(AutomaCareApp(demoClient: client));
    await tester.ensureVisible(find.text('Start local demo'));
    await tester.tap(find.text('I will use synthetic examples only'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Start local demo'));
    await tester.pumpAndSettle();
    expect(find.text('Synthetic profile A'), findsOneWidget);
    await tester.ensureVisible(find.text('Add Routine check-in'));
    await tester.tap(find.text('Add Routine check-in'));
    await tester.pumpAndSettle();
    expect(find.text('Routine check-in'), findsOneWidget);
    await tester.ensureVisible(find.text('End and clear session'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('End and clear session'));
    await tester.pumpAndSettle();
    expect(client.closed, isTrue);
    expect(find.text('Synthetic profile A'), findsNothing);
  });
}
