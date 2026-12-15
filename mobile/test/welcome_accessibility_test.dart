import 'package:automa_care/main.dart';
import 'package:automa_care/demo_client.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

class UnusedDemo implements DemoClient {
  @override
  Future<DemoWorkspace> start() => throw UnimplementedError();
  @override
  Future<DemoWorkspace> add(DemoEvent event) => throw UnimplementedError();
  @override
  Future<void> close() => throw UnimplementedError();
}

void main() {
  testWidgets('welcome controls follow mobile accessibility guidelines', (
    tester,
  ) async {
    final semantics = tester.ensureSemantics();
    await tester.pumpWidget(AutomaCareApp(demoClient: UnusedDemo()));
    await tester.pumpAndSettle();
    await expectLater(tester, meetsGuideline(androidTapTargetGuideline));
    await expectLater(tester, meetsGuideline(iOSTapTargetGuideline));
    await expectLater(tester, meetsGuideline(labeledTapTargetGuideline));
    await expectLater(tester, meetsGuideline(textContrastGuideline));
    semantics.dispose();
  });
  testWidgets('welcome heading remains readable on a narrow dark screen', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(320, 640);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final semantics = tester.ensureSemantics();
    await tester.pumpWidget(
      MaterialApp(
        theme: ThemeData(
          colorScheme: ColorScheme.fromSeed(
            seedColor: const Color(0xFF176B68),
            brightness: Brightness.dark,
          ),
        ),
        home: const MediaQuery(
          data: MediaQueryData(
            size: Size(320, 640),
            textScaler: TextScaler.linear(2),
          ),
          child: CareHomePage(),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Your care, clearly organized'), findsOneWidget);
    final heading = tester.getSemantics(
      find.text('Your care, clearly organized'),
    );
    expect(heading.flagsCollection.isHeader, isTrue);
    expect(tester.takeException(), isNull);
    semantics.dispose();
  });
}
