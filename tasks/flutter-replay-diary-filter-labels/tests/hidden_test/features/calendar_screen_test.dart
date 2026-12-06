import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/domain/journal_entry.dart';
import 'package:photo_journal/features/calendar/journal_calendar_screen.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:provider/provider.dart';

void main() {
  testWidgets('marks days with entries and reveals the selected day', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(400, 850));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    final controller = _controllerWithEntries(<JournalEntry>[
      _entry('breakfast', DateTime(2026, 8, 12, 8), 'Breakfast by the lake'),
      _entry('sunset', DateTime(2026, 8, 12, 20), 'A pink sunset'),
      _entry('other', DateTime(2026, 8, 18, 12), 'Another day'),
    ]);
    addTearDown(controller.dispose);

    await tester.pumpWidget(_app(controller: controller));

    expect(
      find.byKey(const ValueKey('calendar-entry-marker-2026-08-12')),
      findsOneWidget,
    );
    await tester.tap(find.byKey(const ValueKey('calendar-day-2026-08-12')));
    await tester.pump();

    expect(find.text('Breakfast by the lake'), findsOneWidget);
    expect(find.text('A pink sunset'), findsOneWidget);
    expect(find.text('Another day'), findsNothing);
  });

  testWidgets('moves to previous and next months', (tester) async {
    await tester.binding.setSurfaceSize(const Size(400, 850));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    final controller = _controllerWithEntries(const <JournalEntry>[]);
    addTearDown(controller.dispose);

    await tester.pumpWidget(_app(controller: controller));

    expect(find.text('August 2026'), findsOneWidget);
    await tester.tap(find.byKey(const Key('calendar-next-month')));
    await tester.pump();
    expect(find.text('September 2026'), findsOneWidget);

    await tester.tap(find.byKey(const Key('calendar-previous-month')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('calendar-previous-month')));
    await tester.pump();
    expect(find.text('July 2026'), findsOneWidget);
  });

  testWidgets('uses square cells for photo and simple calendar days', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(400, 850));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    final controller = _controllerWithEntries(const <JournalEntry>[]);
    addTearDown(controller.dispose);

    await tester.pumpWidget(_app(controller: controller));

    final grid = tester.widget<GridView>(
      find.byKey(const ValueKey('calendar-grid-2026-8')),
    );
    final delegate =
        grid.gridDelegate as SliverGridDelegateWithFixedCrossAxisCount;
    expect(delegate.childAspectRatio, 1);
  });

  testWidgets('defaults to photo thumbnails and can switch to simple markers', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(400, 850));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    final controller = _controllerWithEntries(<JournalEntry>[
      _entry(
        'photo',
        DateTime(2026, 8, 12, 8),
        'A photographed day',
        photoUris: const <String>['/missing/photo.png'],
      ),
    ]);
    addTearDown(controller.dispose);

    await tester.pumpWidget(_app(controller: controller));
    await tester.pump();

    expect(
      find.byKey(const ValueKey('calendar-thumbnail-2026-08-12')),
      findsOneWidget,
    );
    expect(
      find.byKey(const ValueKey('calendar-entry-marker-2026-08-12')),
      findsNothing,
    );

    await tester.tap(find.byKey(const ValueKey('calendar-view-filter')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Simple'));
    await tester.pumpAndSettle();

    expect(
      find.byKey(const ValueKey('calendar-thumbnail-2026-08-12')),
      findsNothing,
    );
    expect(
      find.byKey(const ValueKey('calendar-entry-marker-2026-08-12')),
      findsOneWidget,
    );

    await tester.tap(find.byKey(const ValueKey('calendar-view-filter')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Photos'));
    await tester.pumpAndSettle();
    expect(
      find.byKey(const ValueKey('calendar-thumbnail-2026-08-12')),
      findsOneWidget,
    );
  });

  testWidgets('reports a normalized selected date through the callback', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(400, 850));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    final controller = _controllerWithEntries(const <JournalEntry>[]);
    addTearDown(controller.dispose);
    DateTime? selectedDay;

    await tester.pumpWidget(
      _app(
        controller: controller,
        screen: JournalCalendarScreen(
          initialMonth: DateTime(2026, 8, 30, 22),
          onDayTap: (day) => selectedDay = day,
        ),
      ),
    );
    await tester.tap(find.byKey(const ValueKey('calendar-day-2026-08-07')));

    expect(selectedDay, DateTime(2026, 8, 7));
  });

  testWidgets('selected-day entries show thumbnails and open when tapped', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(400, 850));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    final entry = _entry(
      'photo',
      DateTime(2026, 8, 12, 8),
      'A photographed day',
      photoUris: const <String>['/missing/photo.png'],
    );
    final controller = _controllerWithEntries(<JournalEntry>[entry]);
    addTearDown(controller.dispose);
    JournalEntry? openedEntry;

    await tester.pumpWidget(
      _app(
        controller: controller,
        screen: JournalCalendarScreen(
          initialMonth: DateTime(2026, 8),
          onEntryTap: (selected) => openedEntry = selected,
        ),
      ),
    );
    await tester.tap(find.byKey(const ValueKey('calendar-day-2026-08-12')));
    await tester.pump();

    expect(
      find.byKey(const ValueKey('calendar-entry-thumbnail-photo')),
      findsOneWidget,
    );
    await tester.tap(find.byKey(const ValueKey('calendar-entry-photo')));
    expect(openedEntry, entry);
  });
}

Widget _app({required JournalController controller, Widget? screen}) {
  return ChangeNotifierProvider<JournalController>.value(
    value: controller,
    child: MaterialApp(
      home: screen ?? JournalCalendarScreen(initialMonth: DateTime(2026, 8)),
    ),
  );
}

JournalController _controllerWithEntries(List<JournalEntry> entries) {
  final controller = JournalController(
    store: MemoryJournalStore(),
    clock: () => DateTime(2026, 8, 23, 12),
  );
  controller.value = controller.value.copyWith(entries: entries);
  return controller;
}

JournalEntry _entry(
  String id,
  DateTime occurredAt,
  String body, {
  List<String> photoUris = const <String>[],
}) {
  return JournalEntry(
    id: id,
    diaryId: JournalController.defaultDiaryId,
    occurredAt: occurredAt,
    createdAt: occurredAt,
    updatedAt: occurredAt,
    body: body,
    photoUris: photoUris,
  );
}
