import 'package:automa_care/profile_client.dart';
import 'package:automa_care/profile_page.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

class FakeProfiles implements ProfileClient {
  final profiles = <CareProfile>[];
  bool registered = false;
  bool signedOut = false;
  bool expired = false;

  @override
  Future<void> register(String handle, String password) async =>
      registered = true;
  @override
  Future<void> login(String handle, String password) async {}
  @override
  Future<List<CareProfile>> list() async {
    if (expired) throw const ProfileRequestException(401);
    return List.of(profiles);
  }

  @override
  Future<void> save(String label, String ageBand, {String? id}) async {
    if (id != null) profiles.removeWhere((p) => p.id == id);
    profiles.add(CareProfile(id ?? 'profile-1', label, ageBand));
  }

  @override
  Future<void> revoke(String id) async =>
      profiles.removeWhere((p) => p.id == id);
  @override
  Future<void> logout() async => signedOut = true;
  @override
  void forget() => signedOut = true;
}

void main() {
  testWidgets('consent is required, profile can be revoked and session ended', (
    tester,
  ) async {
    final client = FakeProfiles();
    await tester.pumpWidget(MaterialApp(home: ProfilePage(client: client)));
    await tester.enterText(
      find.byType(TextFormField).last,
      'synthetic_passphrase',
    );
    await tester.ensureVisible(find.text('Create account and sign in'));
    await tester.tap(find.text('Create account and sign in'));
    await tester.pumpAndSettle();
    expect(client.registered, isTrue);
    await tester.ensureVisible(find.text('Save profile'));
    expect(
      tester
          .widget<FilledButton>(
            find.widgetWithText(FilledButton, 'Save profile'),
          )
          .onPressed,
      isNull,
    );
    await tester.ensureVisible(
      find.text('I consent to storing this synthetic profile locally'),
    );
    await tester.tap(
      find.text('I consent to storing this synthetic profile locally'),
    );
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Save profile'));
    await tester.tap(find.text('Save profile'));
    await tester.pumpAndSettle();
    expect(client.profiles, hasLength(1));
    await tester.ensureVisible(find.text('Revoke'));
    await tester.tap(find.text('Revoke'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Revoke and delete'));
    await tester.pumpAndSettle();
    expect(client.profiles, isEmpty);
    await tester.ensureVisible(find.text('Sign out'));
    await tester.tap(find.text('Sign out'));
    await tester.pumpAndSettle();
    expect(client.signedOut, isTrue);
    expect(find.text('Sign in'), findsOneWidget);
  });

  testWidgets('expired sessions return to sign in', (tester) async {
    final client = FakeProfiles()..expired = true;
    await tester.pumpWidget(MaterialApp(home: ProfilePage(client: client)));
    await tester.enterText(
      find.byType(TextFormField).last,
      'synthetic_passphrase',
    );
    await tester.ensureVisible(find.text('Sign in'));
    await tester.tap(find.text('Sign in'));
    await tester.pumpAndSettle();
    expect(client.signedOut, isTrue);
    expect(find.text('Sign-in failed or the session expired.'), findsOneWidget);
  });
}
