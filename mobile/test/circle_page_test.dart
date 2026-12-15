import 'package:automa_care/circle_client.dart';
import 'package:automa_care/circle_page.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

class FakeCircle implements CircleClient {
  bool invited = false;
  bool accepted = false;
  bool ended = false;
  final code = List.filled(43, 'a').join();
  @override
  Future<List<CircleShare>> owned(String profile) async => invited
      ? [
          CircleShare(
            'share',
            accepted ? 'active' : 'pending',
            'synthetic_carer',
            1,
          ),
        ]
      : [];
  @override
  Future<CircleInvitation> invite(String profile, String handle) async {
    invited = true;
    return CircleInvitation('share', code);
  }

  @override
  Future<List<CircleShare>> inbox() async => invited
      ? [
          CircleShare(
            'share',
            accepted ? 'active' : 'pending',
            'synthetic_owner',
            1,
          ),
        ]
      : [];
  @override
  Future<void> accept(String share, String code) async => accepted = true;
  @override
  Future<Map<String, String>> summary(String share, String code) async => {
    'label': 'synthetic_profile',
    'age_band': 'adult',
  };
  @override
  Future<void> revokeShare(String profile, String share) async => ended = true;
  @override
  Future<void> closeShare(String share) async => ended = true;
  @override
  Future<List<String>> notifications() async => ['invited'];
}

void main() {
  testWidgets('owner and caregiver explicitly consent to a synthetic share', (
    tester,
  ) async {
    final client = FakeCircle();
    await tester.pumpWidget(
      MaterialApp(
        home: CirclePage(client: client, profile: 'profile'),
      ),
    );
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), 'synthetic_carer');
    await tester.pumpAndSettle();
    final invite = find.widgetWithText(FilledButton, 'Create invitation');
    expect(tester.widget<FilledButton>(invite).onPressed, isNull);
    await tester.tap(
      find.text(
        'Consent to sharing this synthetic profile summary with this account',
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(invite);
    await tester.pumpAndSettle();
    expect(client.invited, isTrue);
    expect(find.text(client.code), findsOneWidget);
    await tester.pumpWidget(MaterialApp(home: CirclePage(client: client)));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Accept'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), client.code);
    await tester.pumpAndSettle();
    final proceed = find.widgetWithText(FilledButton, 'Continue');
    expect(tester.widget<FilledButton>(proceed).onPressed, isNull);
    await tester.tap(
      find.text('I consent to receiving this synthetic profile summary'),
    );
    await tester.pumpAndSettle();
    await tester.tap(proceed);
    await tester.pumpAndSettle();
    expect(client.accepted, isTrue);
    expect(find.text('View summary'), findsOneWidget);
  });
}
