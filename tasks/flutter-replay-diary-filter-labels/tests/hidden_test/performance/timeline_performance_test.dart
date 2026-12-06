import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/domain/journal_entry.dart';
import 'package:photo_journal/features/timeline/timeline_screen.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:provider/provider.dart';

/// Guards the timeline against building the whole journal.
///
/// The timeline used to nest a sliver group per day. Every group had to report
/// a scroll extent, so the viewport built one entry card — and decoded one
/// photo — for every day in the journal, however far off screen. With 5,000
/// entries that saturated the image cache and made returning from an entry
/// re-read and re-decode a screenful of photos from disk.
void main() {
  testWidgets('builds only a screenful of entries out of 10,000', (
    tester,
  ) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    controller.value = controller.value.copyWith(
      entries: List<JournalEntry>.generate(10000, _entry),
    );

    var photoBuilds = 0;
    await tester.pumpWidget(
      _timelineApp(controller, onPhotoBuild: () => photoBuilds++),
    );
    await tester.pumpAndSettle();

    expect(controller.value.visibleEntries, hasLength(10000));
    expect(photoBuilds, greaterThan(0), reason: 'timeline should show photos');
    expect(
      photoBuilds,
      lessThan(30),
      reason:
          'only on-screen entries should resolve a photo; the old sliver-group-'
          'per-day timeline resolved one for every day in the journal',
    );
  });

  testWidgets('scrolling does not accumulate built entries without bound', (
    tester,
  ) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    controller.value = controller.value.copyWith(
      entries: List<JournalEntry>.generate(10000, _entry),
    );

    var photoBuilds = 0;
    await tester.pumpWidget(
      _timelineApp(controller, onPhotoBuild: () => photoBuilds++),
    );
    await tester.pumpAndSettle();

    final scrollable = find.byType(Scrollable).first;
    for (var i = 0; i < 10; i++) {
      await tester.drag(scrollable, const Offset(0, -1200));
      await tester.pump();
    }
    await tester.pumpAndSettle();

    // Ten screens of scrolling should resolve on the order of the entries
    // actually passed, not the whole journal.
    expect(
      photoBuilds,
      lessThan(200),
      reason: 'scrolling should resolve photos progressively',
    );
  });

  testWidgets('derived views are computed once per state, not per read', (
    tester,
  ) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    controller.value = controller.value.copyWith(
      entries: List<JournalEntry>.generate(10000, _entry),
    );

    final state = controller.value;
    // Same instance on every read: the calendar asks for 42 days per month
    // grid, and each read used to re-filter and re-sort the whole journal.
    expect(state.visibleEntries, same(state.visibleEntries));

    final day = state.visibleEntries.first.occurredAt;
    final forDay = state.entriesForDay(day);
    expect(forDay, isNotEmpty);
    expect(state.entriesForDay(day), hasLength(forDay.length));
  });
}

Widget _timelineApp(
  JournalController controller, {
  required VoidCallback onPhotoBuild,
}) {
  return ChangeNotifierProvider<JournalController>.value(
    value: controller,
    child: MaterialApp(
      home: TimelineScreen(
        // Counts how many entry photos the timeline asks to build, which is
        // what drives image decoding and cache pressure on a real device.
        photoBuilder: (context, photoUri) {
          onPhotoBuild();
          return const ColoredBox(color: Color(0xFF000000));
        },
      ),
    ),
  );
}

JournalEntry _entry(int index) {
  // One entry per day, which is the shape that produced a sliver group per
  // entry in the old timeline.
  final timestamp = DateTime(2026, 8, 23).subtract(Duration(days: index));
  return JournalEntry(
    id: 'perf-$index',
    diaryId: JournalController.defaultDiaryId,
    occurredAt: timestamp,
    createdAt: timestamp,
    updatedAt: timestamp,
    body: 'Entry $index of a long journal.',
    photoUris: const <String>['assets/imported/images/1754742253376.png'],
  );
}
