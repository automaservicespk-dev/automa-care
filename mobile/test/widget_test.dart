import 'package:flutter_test/flutter_test.dart';
import 'package:automa_care/main.dart';

void main() {
  testWidgets('shows safe development preview', (tester) async {
    await tester.pumpWidget(const AutomaCareApp());
    expect(find.text('Automa Care'), findsOneWidget);
    expect(find.text('Clinical features are disabled'), findsOneWidget);
  });
}
