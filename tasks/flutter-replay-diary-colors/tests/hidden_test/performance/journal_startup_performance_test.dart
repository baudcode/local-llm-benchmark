import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/sqlite_journal_store.dart';
import 'package:photo_journal/domain/diary.dart';
import 'package:photo_journal/domain/journal_entry.dart';
import 'package:photo_journal/domain/journal_snapshot.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

/// Measures what it costs to open a large journal.
///
/// The timeline no longer builds the whole journal (see
/// timeline_performance_test.dart), so what remains of "database-paged
/// browsing" in docs/plans/current.md is startup: `JournalController.initialize`
/// reads every diary, entry and photo row into `JournalState` before the first
/// frame. These numbers say whether that is worth replacing with paging.
///
/// Diagnostic rather than a hard timing assertion — host load varies. Run with:
///   flutter test test/performance/journal_startup_performance_test.dart -r expanded
void main() {
  sqfliteFfiInit();
  databaseFactory = databaseFactoryFfi;

  for (final entryCount in <int>[1000, 5000, 10000]) {
    test('reports startup cost for $entryCount entries', () async {
      final root = await Directory.systemTemp.createTemp('journal-bench-');
      addTearDown(() => root.delete(recursive: true));

      final seedStore = await SqliteJournalStore.open(rootDirectory: root);
      final seedWatch = Stopwatch()..start();
      await seedStore.save(_snapshot(entryCount));
      seedWatch.stop();
      await seedStore.close();

      final baselineRss = ProcessInfo.currentRss;

      final openWatch = Stopwatch()..start();
      final store = await SqliteJournalStore.open(rootDirectory: root);
      openWatch.stop();

      final controller = JournalController(store: store);
      addTearDown(controller.dispose);

      final loadWatch = Stopwatch()..start();
      await controller.initialize();
      loadWatch.stop();

      final loadedRss = ProcessInfo.currentRss;

      // First read of each derived view, which is what the first frame pays.
      final derivedWatch = Stopwatch()..start();
      final visible = controller.value.visibleEntries;
      final firstDay = controller.value.entriesForDay(visible.first.occurredAt);
      derivedWatch.stop();

      expect(visible, hasLength(entryCount));
      expect(firstDay, isNotEmpty);

      // ignore: avoid_print
      print(
        'STARTUP_BENCHMARK entries=$entryCount '
        'seed_ms=${seedWatch.elapsedMilliseconds} '
        'open_db_ms=${openWatch.elapsedMilliseconds} '
        'initialize_ms=${loadWatch.elapsedMilliseconds} '
        'derived_views_ms=${derivedWatch.elapsedMilliseconds} '
        'rss_growth_mib=${((loadedRss - baselineRss) / 1048576).toStringAsFixed(1)}',
      );

      await store.close();
    }, timeout: const Timeout(Duration(minutes: 5)));
  }
}

JournalSnapshot _snapshot(int entryCount) {
  final created = DateTime(2020, 1, 1);
  return JournalSnapshot(
    diaries: <Diary>[
      Diary(
        id: JournalController.defaultDiaryId,
        name: 'Journal',
        colorValue: 0xFF2196F3,
        createdAt: created,
      ),
    ],
    entries: List<JournalEntry>.generate(entryCount, (index) {
      final when = DateTime(2026, 8, 23).subtract(Duration(hours: index * 7));
      return JournalEntry(
        id: 'bench-$index',
        diaryId: JournalController.defaultDiaryId,
        occurredAt: when,
        createdAt: when,
        updatedAt: when,
        body:
            'Entry $index of a long journal, with enough text to look like a '
            'real note rather than a stub.',
        photoUris: <String>['images/bench-$index.jpg'],
      );
    }),
  );
}
