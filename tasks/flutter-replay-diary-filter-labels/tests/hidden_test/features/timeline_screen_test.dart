import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/domain/journal_entry.dart';
import 'package:photo_journal/features/timeline/timeline_screen.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:provider/provider.dart';

void main() {
  testWidgets('shows a helpful empty state', (tester) async {
    final controller = _controllerWithEntries(const <JournalEntry>[]);
    addTearDown(controller.dispose);

    await tester.pumpWidget(_app(controller: controller));

    expect(find.byKey(const Key('timeline-empty-state')), findsOneWidget);
    expect(find.text('Your journal is ready'), findsOneWidget);
    expect(find.textContaining('Add a photo'), findsOneWidget);
  });

  testWidgets('groups entries by date in reverse chronological order', (
    tester,
  ) async {
    final entries = <JournalEntry>[
      _entry('old', DateTime(2026, 8, 20, 20), 'An older memory'),
      _entry('morning', DateTime(2026, 8, 23, 8, 15), 'Morning walk'),
      _entry('evening', DateTime(2026, 8, 23, 19, 45), 'Evening light'),
    ];
    final controller = _controllerWithEntries(entries);
    addTearDown(controller.dispose);

    await tester.pumpWidget(_app(controller: controller));

    expect(find.text('Sunday, August 23, 2026'), findsOneWidget);
    expect(find.text('Thursday, August 20, 2026'), findsOneWidget);
    // Two day headings, one per date group. Asserted through the rendered
    // headings rather than the sliver structure, so the timeline stays free to
    // change how it lays them out.
    expect(
      find.byWidgetPredicate((widget) {
        final key = widget.key;
        return key is ValueKey<String> &&
            key.value.startsWith('timeline-date-');
      }),
      findsNWidgets(2),
    );
    expect(
      tester
          .getTopLeft(find.byKey(const ValueKey('timeline-entry-evening')))
          .dy,
      lessThan(
        tester
            .getTopLeft(find.byKey(const ValueKey('timeline-entry-morning')))
            .dy,
      ),
    );
    expect(
      tester
          .getTopLeft(find.byKey(const ValueKey('timeline-entry-morning')))
          .dy,
      lessThan(
        tester.getTopLeft(find.byKey(const ValueKey('timeline-entry-old'))).dy,
      ),
    );
  });

  testWidgets('reports the tapped entry to the navigation callback', (
    tester,
  ) async {
    final entry = _entry('tapped', DateTime(2026, 8, 23, 14), 'Tap me');
    final controller = _controllerWithEntries(<JournalEntry>[entry]);
    addTearDown(controller.dispose);
    JournalEntry? tappedEntry;

    await tester.pumpWidget(
      _app(
        controller: controller,
        screen: TimelineScreen(onEntryTap: (value) => tappedEntry = value),
      ),
    );
    await tester.tap(find.byKey(const ValueKey('timeline-entry-tapped')));

    expect(tappedEntry, same(entry));
  });

  testWidgets('selects multiple timeline entries from selection mode', (
    tester,
  ) async {
    final first = _entry('first', DateTime(2026, 8, 23, 14), 'First entry');
    final second = _entry('second', DateTime(2026, 8, 23, 13), 'Second entry');
    final controller = _controllerWithEntries(<JournalEntry>[first, second]);
    addTearDown(controller.dispose);

    await tester.pumpWidget(_app(controller: controller));
    await tester.longPress(
      find.byKey(const ValueKey<String>('timeline-entry-first')),
    );
    await tester.pump();

    expect(find.text('1 selected'), findsOneWidget);
    expect(
      find.byKey(const ValueKey<String>('timeline-entry-selected-first')),
      findsOneWidget,
    );

    await tester.tap(
      find.byKey(const ValueKey<String>('timeline-entry-second')),
    );
    await tester.pump();

    expect(find.text('2 selected'), findsOneWidget);
    expect(
      find.byKey(const ValueKey<String>('timeline-entry-selected-second')),
      findsOneWidget,
    );
  });

  testWidgets('moves selected timeline entries to trash together', (
    tester,
  ) async {
    final first = _entry('first', DateTime(2026, 8, 23, 14), 'First entry');
    final second = _entry('second', DateTime(2026, 8, 23, 13), 'Second entry');
    final controller = _controllerWithEntries(<JournalEntry>[first, second]);
    addTearDown(controller.dispose);

    await tester.pumpWidget(_app(controller: controller));
    await tester.longPress(
      find.byKey(const ValueKey<String>('timeline-entry-first')),
    );
    await tester.pump();
    await tester.tap(
      find.byKey(const ValueKey<String>('timeline-entry-second')),
    );
    await tester.pump();

    await tester.tap(
      find.byKey(const ValueKey<String>('delete-selected-timeline-entries')),
    );
    await tester.pumpAndSettle();

    expect(find.text('Delete 2 entries?'), findsOneWidget);
    await tester.tap(
      find.byKey(const ValueKey<String>('confirm-batch-delete')),
    );
    await tester.pump();

    expect(controller.value.visibleEntries, isEmpty);
    expect(controller.value.trashedEntries, hasLength(2));
    expect(find.byKey(const Key('timeline-empty-state')), findsOneWidget);
    await controller.flush();
  });

  testWidgets('does not add details padding below a photo-only entry', (
    tester,
  ) async {
    final occurredAt = DateTime(2026, 8, 23, 14);
    final entry = JournalEntry(
      id: 'photo-only',
      diaryId: JournalController.defaultDiaryId,
      occurredAt: occurredAt,
      createdAt: occurredAt,
      updatedAt: occurredAt,
      body: '',
      photoUris: const <String>['photo.png'],
    );
    final controller = _controllerWithEntries(<JournalEntry>[entry]);
    addTearDown(controller.dispose);

    await tester.pumpWidget(
      _app(
        controller: controller,
        screen: TimelineScreen(
          photoBuilder: (context, uri) =>
              const ColoredBox(color: Color(0xFF333333)),
        ),
      ),
    );

    final card = find.byKey(const ValueKey('timeline-entry-photo-only'));
    final cardSize = tester.getSize(card);
    expect(cardSize.height, cardSize.width * 3 / 4);
  });

  testWidgets('opens note search from the timeline app bar', (tester) async {
    final controller = _controllerWithEntries(<JournalEntry>[
      _entry('note', DateTime(2026, 8, 23, 14), 'A searchable note'),
    ]);
    addTearDown(controller.dispose);

    await tester.pumpWidget(_app(controller: controller));
    await tester.tap(find.byKey(const ValueKey<String>('open-journal-search')));
    await tester.pumpAndSettle();

    expect(
      find.byKey(const ValueKey<String>('journal-search-field')),
      findsOneWidget,
    );
    expect(find.text('Search 1 note'), findsOneWidget);
  });
}

Widget _app({
  required JournalController controller,
  Widget screen = const TimelineScreen(),
}) {
  return ChangeNotifierProvider<JournalController>.value(
    value: controller,
    child: MaterialApp(home: screen),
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

JournalEntry _entry(String id, DateTime occurredAt, String body) {
  return JournalEntry(
    id: id,
    diaryId: JournalController.defaultDiaryId,
    occurredAt: occurredAt,
    createdAt: occurredAt,
    updatedAt: occurredAt,
    body: body,
  );
}
