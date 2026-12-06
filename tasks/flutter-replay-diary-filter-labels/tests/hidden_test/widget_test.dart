import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/app/photo_journal_app.dart';
import 'package:photo_journal/data/instant_diary_archive.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/state/journal_controller.dart';

void main() {
  testWidgets('user creates an autosaved moment and sees it in the timeline', (
    tester,
  ) async {
    final store = MemoryJournalStore();
    final controller = JournalController(
      store: store,
      clock: () => DateTime(2026, 8, 23, 9, 30),
    );
    addTearDown(controller.dispose);

    await tester.pumpWidget(PhotoJournalApp(controller: controller));
    await tester.pumpAndSettle();

    expect(find.text('Your journal is ready'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey<String>('new-entry')));
    await tester.pumpAndSettle();

    await tester.enterText(
      find.byKey(const Key('entryBodyField')),
      'Coffee in the late-summer sun.',
    );
    await tester.pageBack();
    await tester.pumpAndSettle();

    expect(find.text('Coffee in the late-summer sun.'), findsOneWidget);
    expect(
      store.snapshot!.entries.single.body,
      'Coffee in the late-summer sun.',
    );
  });

  testWidgets('mobile navigation exposes the core journeys and settings', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(390, 844));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);

    await tester.pumpWidget(PhotoJournalApp(controller: controller));
    await tester.pumpAndSettle();

    await tester.tap(find.text('Calendar'));
    await tester.pumpAndSettle();
    expect(find.byType(CalendarDatePicker), findsNothing);
    expect(find.byKey(const Key('calendar-day-prompt')), findsOneWidget);

    await tester.tap(find.text('Diaries'));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey<String>('create-diary')), findsOneWidget);

    expect(
      find.descendant(
        of: find.byType(NavigationBar),
        matching: find.text('Trash'),
      ),
      findsNothing,
    );

    await tester.tap(find.text('Settings'));
    await tester.pumpAndSettle();
    expect(
      find.byKey(const ValueKey<String>('theme-selector')),
      findsOneWidget,
    );

    await tester.tap(find.byKey(const Key('open-trash')));
    await tester.pumpAndSettle();
    expect(find.text('Trash is empty'), findsOneWidget);

    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('open-trash')), findsOneWidget);
  });

  testWidgets('settings exposes ZIP backup controls for the device store', (
    tester,
  ) async {
    final controller = JournalController(
      store: MemoryJournalStore(),
      archive: InstantDiaryArchive(
        rootDirectory: Directory.systemTemp,
        imagesDirectory: Directory.systemTemp,
      ),
    );
    addTearDown(controller.dispose);

    await tester.pumpWidget(PhotoJournalApp(controller: controller));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Settings'));
    await tester.pumpAndSettle();

    await tester.scrollUntilVisible(
      find.byKey(const ValueKey<String>('export-backup')),
      200,
    );
    expect(find.byKey(const ValueKey<String>('export-backup')), findsOneWidget);
    expect(find.byKey(const ValueKey<String>('import-backup')), findsOneWidget);
  });
}
