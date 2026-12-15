import 'package:automa_care/assistant_client.dart';
import 'package:automa_care/assistant_page.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

class FakeAssistant implements AssistantClient {
  final threadList = <MaThread>[];
  final messageList = <MaMessage>[];
  final memoryList = <MaMemory>[];
  @override
  Future<List<MaThread>> threads(String profile) async => List.of(threadList);
  @override
  Future<void> createThread(String profile, String title, String topic) async {
    threadList.add(MaThread('thread-1', title, topic));
  }

  @override
  Future<List<MaMessage>> messages(String profile, String thread) async =>
      List.of(messageList);
  @override
  Future<void> send(String profile, String thread, String text) async {
    messageList.add(MaMessage('user', text));
    messageList.add(
      const MaMessage(
        'assistant',
        'Clinical actions are disabled.',
        references: [
          MaReference(
            'Visit reference',
            'Synthetic reference summary',
            'https://www.nhs.uk/',
          ),
        ],
      ),
    );
  }

  @override
  Future<void> deleteThread(String profile, String thread) async {
    threadList.clear();
    messageList.clear();
  }

  @override
  Future<List<MaMemory>> memories(String profile) async => List.of(memoryList);
  @override
  Future<List<MaMemory>> context(String profile, String thread) async =>
      List.of(memoryList);
  @override
  Future<void> addMemory(String profile, String topic, String text) async {
    memoryList.add(MaMemory('memory-1', topic, text));
  }

  @override
  Future<void> deleteMemory(String profile, String id) async =>
      memoryList.clear();
}

void main() {
  testWidgets('conversation and memory require separate consent', (
    tester,
  ) async {
    final client = FakeAssistant();
    await tester.pumpWidget(
      MaterialApp(
        home: AssistantPage(client: client, profile: 'profile-1'),
      ),
    );
    await tester.pumpAndSettle();
    Future<void> reveal(String label) async {
      await tester.scrollUntilVisible(
        find.text(label),
        300,
        scrollable: find.byType(Scrollable).first,
      );
    }

    await reveal('Create conversation');
    expect(
      tester
          .widget<FilledButton>(
            find.widgetWithText(FilledButton, 'Create conversation'),
          )
          .onPressed,
      isNull,
    );
    await reveal('Consent to storing this synthetic conversation locally');
    await tester.tap(
      find.text('Consent to storing this synthetic conversation locally'),
    );
    await tester.pumpAndSettle();
    await reveal('Create conversation');
    await tester.tap(find.text('Create conversation'));
    await tester.pumpAndSettle();
    expect(client.threadList, hasLength(1));
    final threadTile = find.widgetWithText(ListTile, 'synthetic_visit');
    await tester.scrollUntilVisible(
      threadTile,
      300,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.tap(threadTile);
    await tester.pumpAndSettle();
    final message = find.byWidgetPredicate(
      (w) => w is TextField && w.decoration?.labelText == 'Synthetic message',
    );
    await tester.scrollUntilVisible(
      message,
      300,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.enterText(message, 'Synthetic: prepare questions');
    await tester.pumpAndSettle();
    await reveal('Send');
    expect(
      tester
          .widget<FilledButton>(find.widgetWithText(FilledButton, 'Send'))
          .onPressed,
      isNotNull,
    );
    await tester.tap(find.text('Send'));
    await tester.pumpAndSettle();
    expect(client.messageList, hasLength(2));
    await reveal('Visit reference');
    expect(find.text('Synthetic reference summary'), findsOneWidget);
    await reveal('Save memory');
    expect(
      tester
          .widget<FilledButton>(
            find.widgetWithText(FilledButton, 'Save memory'),
          )
          .onPressed,
      isNull,
    );
    final memory = find.byWidgetPredicate(
      (w) => w is TextField && w.decoration?.labelText == 'Synthetic memory',
    );
    await tester.scrollUntilVisible(
      memory,
      300,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.enterText(memory, 'Synthetic: prefers short summaries');
    await tester.pumpAndSettle();
    await reveal('Consent to storing this synthetic memory locally');
    await tester.tap(
      find.text('Consent to storing this synthetic memory locally'),
    );
    await tester.pumpAndSettle();
    await reveal('Save memory');
    await tester.tap(find.text('Save memory'));
    await tester.pumpAndSettle();
    expect(client.memoryList, hasLength(1));
  });
}
