import 'package:automa_care/plan_client.dart';
import 'package:automa_care/plan_page.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

class FakePlan implements PlanClient {
  @override
  Future<PlanAccess> planAccess() async =>
      const PlanAccess('free', ['reminders']);
}

void main() {
  testWidgets('plan access is read-only with checkout disabled', (
    tester,
  ) async {
    await tester.pumpWidget(MaterialApp(home: PlanPage(client: FakePlan())));
    await tester.pumpAndSettle();
    expect(find.textContaining('Current plan · free'), findsOneWidget);
    expect(find.text('reminders'), findsOneWidget);
    expect(
      find.text('Checkout is disabled. No payment can be made here.'),
      findsOneWidget,
    );
    expect(find.byType(FilledButton), findsNothing);
  });
}
