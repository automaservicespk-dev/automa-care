import 'dart:io';

import 'package:automa_care/profile_client.dart';

void check(bool value, String message) {
  if (!value) throw StateError(message);
}

Future<void> main(List<String> args) async {
  final client = LoopbackProfileClient(port: int.parse(args.single));
  const handle = 'synthetic_dartcheck';
  const password = 'synthetic dart integration passphrase';
  await client.register(handle, password);
  await client.login(handle, password);
  try {
    await client.save('synthetic_dartcheck', 'adult');
    final profile = (await client.list()).single.id;
    await client.createHealthContext(profile, {
      'conditions': ['synthetic_condition'],
      'medications': [],
      'allergies': [],
      'support_needs': ['interpreter'],
      'communication_style': 'step_by_step',
    });
    check(await client.healthContext(profile) != null, 'Health context failed');
    await client.addMemory(
      profile,
      'visit_prep',
      'Synthetic: prefers short questions',
    );
    await client.createThread(profile, 'synthetic_visit', 'visit_prep');
    final thread = (await client.threads(profile)).single.id;
    await client.send(
      profile,
      thread,
      'Synthetic: prepare questions for a visit',
    );
    final messages = await client.messages(profile, thread);
    check(
      messages.length == 2 && messages.last.role == 'assistant',
      'Conversation failed',
    );
    check((await client.context(profile, thread)).isNotEmpty, 'Context failed');
    await client.saveWellness(profile, 'medium', 'steady', 'usual');
    check(
      (await client.wellnessHistory(profile)).isNotEmpty,
      'Wellness failed',
    );
    await client.enableNotifications(profile, null, '12:00');
    check(
      await client.notificationSettings(profile, null) != null,
      'Notice settings failed',
    );
    await client.disableNotifications(profile, null);
    await client.createAppointment(
      profile,
      'synthetic_visit',
      '2030-01-10',
      '10:00',
    );
    check(
      (await client.healthMap(profile)).any((e) => e.kind == 'appointment'),
      'Timeline failed',
    );
    check(
      (await client.planAccess()).features.isNotEmpty,
      'Entitlements failed',
    );
    await client.createReminder(profile, 'synthetic_check', '12:00');
    final reminders = (await client.reminderDay(profile)).reminders;
    check(reminders.length == 1, 'Reminder failed');
    await client.deleteReminder(profile, reminders.single.id);
    final facilities = await client.searchPublicFacilities('Lahore');
    check(
      facilities.isNotEmpty && facilities.first['source_url'] != null,
      'Directory failed',
    );
    await client.revoke(profile);
    check((await client.list()).isEmpty, 'Profile revocation failed');
  } finally {
    await client.logout();
  }
  stdout.writeln('Dart client synthetic HTTP workflow passed');
}
