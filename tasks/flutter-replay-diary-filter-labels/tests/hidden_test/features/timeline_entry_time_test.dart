import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/domain/diary.dart';
import 'package:photo_journal/domain/journal_entry.dart';
import 'package:photo_journal/domain/journal_snapshot.dart';
import 'package:photo_journal/features/timeline/timeline_screen.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:provider/provider.dart';

void main() {
  testWidgets('hides the entry time by default', (tester) async {
    final controller = _controller();
    addTearDown(controller.dispose);

    await tester.pumpWidget(_app(controller));
    await tester.pumpAndSettle();

    expect(controller.value.showEntryTime, isFalse);
    expect(find.textContaining('AM'), findsNothing);
    expect(find.textContaining('PM'), findsNothing);
    expect(find.byIcon(Icons.schedule), findsNothing);
  });

  testWidgets('shows the entry time once the setting is on', (tester) async {
    final controller = _controller();
    addTearDown(controller.dispose);

    await tester.pumpWidget(_app(controller));
    await tester.pumpAndSettle();

    controller.setShowEntryTime(true);
    await tester.pumpAndSettle();

    expect(find.byIcon(Icons.schedule), findsOneWidget);
    expect(
      find.byKey(const ValueKey<String>('timeline-entry-time-solo')),
      findsOneWidget,
    );
  });

  testWidgets('keeps the photo count badge when the time is hidden', (
    tester,
  ) async {
    final controller = _controller(photoUris: const <String>['a.png', 'b.png']);
    addTearDown(controller.dispose);

    await tester.pumpWidget(_app(controller));
    await tester.pumpAndSettle();

    expect(find.byIcon(Icons.schedule), findsNothing);
    expect(find.byIcon(Icons.collections_outlined), findsOneWidget);
    expect(find.text('2'), findsOneWidget);
  });

  test('the setting survives a reload of the same store', () async {
    final store = MemoryJournalStore(
      JournalSnapshot(
        diaries: <Diary>[
          Diary(
            id: JournalController.defaultDiaryId,
            name: 'Journal',
            colorValue: 0xFF000000,
            createdAt: DateTime(2026, 1, 1),
          ),
        ],
        entries: <JournalEntry>[_entry()],
      ),
    );

    final first = JournalController(store: store);
    await first.initialize();
    expect(first.value.showEntryTime, isFalse);
    first.setShowEntryTime(true);
    await first.flush();
    first.dispose();

    final second = JournalController(store: store);
    addTearDown(second.dispose);
    await second.initialize();

    expect(second.value.showEntryTime, isTrue);
  });

  test('preferences stay out of the exported snapshot', () async {
    final store = MemoryJournalStore();
    final controller = JournalController(store: store);
    addTearDown(controller.dispose);
    await controller.initialize();

    controller.setShowEntryTime(true);
    await controller.flush();

    final snapshotJson = store.snapshot?.toJson().toString() ?? '';
    expect(snapshotJson, isNot(contains('show_entry_time')));
    expect(store.preferences, containsPair('show_entry_time', 'true'));
  });
}

JournalController _controller({
  List<String> photoUris = const <String>['a.png'],
}) {
  final controller = JournalController(store: MemoryJournalStore());
  controller.value = controller.value.copyWith(
    entries: <JournalEntry>[_entry(photoUris: photoUris)],
  );
  return controller;
}

Widget _app(JournalController controller) {
  return ChangeNotifierProvider<JournalController>.value(
    value: controller,
    child: MaterialApp(
      home: TimelineScreen(
        photoBuilder: (context, uri) =>
            const ColoredBox(color: Color(0xFF333333)),
      ),
    ),
  );
}

JournalEntry _entry({List<String> photoUris = const <String>['a.png']}) {
  final timestamp = DateTime(2026, 8, 23, 23, 21);
  return JournalEntry(
    id: 'solo',
    diaryId: JournalController.defaultDiaryId,
    occurredAt: timestamp,
    createdAt: timestamp,
    updatedAt: timestamp,
    body: 'A recorded moment',
    photoUris: photoUris,
  );
}
