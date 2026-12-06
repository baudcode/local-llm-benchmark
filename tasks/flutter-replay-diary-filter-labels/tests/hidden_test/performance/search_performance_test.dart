import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/domain/journal_entry.dart';
import 'package:photo_journal/features/photos/journal_photo.dart';
import 'package:photo_journal/features/search/journal_search_screen.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:provider/provider.dart';

void main() {
  testWidgets('reports 5000-entry search cost and verifies progressive thumbnails', (
    tester,
  ) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);

    await tester.pumpWidget(_benchmarkApp(controller));
    await tester.pump();
    final baselineRss = ProcessInfo.currentRss;

    controller.value = controller.value.copyWith(
      entries: List<JournalEntry>.generate(5000, _benchmarkEntry),
    );
    await tester.pump();
    final entriesRss = ProcessInfo.currentRss;
    final searchField = find.byKey(
      const ValueKey<String>('journal-search-field'),
    );
    Future<void> enterSearch(String query) async {
      await tester.enterText(searchField, query);
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 121));
      await tester.pump();
    }

    // Warm up JIT compilation and the first search-screen layout before
    // recording timings.
    await enterSearch('common');
    await enterSearch('journal');
    final warmedRss = ProcessInfo.currentRss;

    final samples = <Duration>[];
    const queries = <String>[
      'common',
      'journal',
      'memory',
      'entry',
      'common',
      'journal',
      'memory',
      'entry',
      'common',
      'journal',
      'memory',
      'entry',
    ];
    for (final query in queries) {
      final stopwatch = Stopwatch()..start();
      await enterSearch(query);
      stopwatch.stop();
      samples.add(stopwatch.elapsed);
    }

    expect(find.text('100+ results'), findsOneWidget);

    final builtThumbnails = find
        .byWidgetPredicate((widget) {
          final key = widget.key;
          return key is ValueKey<String> &&
              key.value.startsWith('journal-search-thumbnail-');
        })
        .evaluate()
        .length;
    final builtImages = find.byType(Image).evaluate().length;
    expect(builtThumbnails, greaterThan(0));
    expect(builtThumbnails, lessThan(50));
    expect(builtImages, builtThumbnails);
    for (final image in tester.widgetList<Image>(find.byType(Image))) {
      expect(image.image, isA<ResizeImage>());
      expect((image.image as ResizeImage).width, journalThumbnailDecodeWidth);
    }

    await tester.pumpAndSettle();
    final searchRss = ProcessInfo.currentRss;
    final sortedSamples = samples.toList()
      ..sort((left, right) => left.compareTo(right));
    final averageMicros =
        samples.fold<int>(0, (sum, duration) => sum + duration.inMicroseconds) /
        samples.length;
    final p95 = sortedSamples[((sortedSamples.length - 1) * 0.95).round()];
    final imageCache = PaintingBinding.instance.imageCache;

    // This is intentionally diagnostic rather than a hard timing assertion:
    // host load and debug/JIT mode vary considerably between machines.
    // The behavioral assertions above protect the lazy-building strategy.
    // Run with: flutter test test/performance/search_performance_test.dart -r expanded
    // ignore: avoid_print
    print(
      'SEARCH_BENCHMARK entries=5000 '
      'entry_rss_delta_mib=${_mib(entriesRss - baselineRss)} '
      'warmup_rss_growth_mib=${_mib(warmedRss - entriesRss)} '
      'measured_search_rss_growth_mib=${_mib(searchRss - warmedRss)} '
      'average_search_and_frame_ms=${(averageMicros / 1000).toStringAsFixed(2)} '
      'p95_search_and_frame_ms=${(p95.inMicroseconds / 1000).toStringAsFixed(2)} '
      'max_search_and_frame_ms=${(sortedSamples.last.inMicroseconds / 1000).toStringAsFixed(2)} '
      'built_thumbnails=$builtThumbnails '
      'image_cache_mib=${_mib(imageCache.currentSizeBytes)} '
      'image_cache_limit_mib=${_mib(imageCache.maximumSizeBytes)}',
    );
  });
}

Widget _benchmarkApp(JournalController controller) {
  return ChangeNotifierProvider<JournalController>.value(
    value: controller,
    child: const MaterialApp(home: JournalSearchScreen()),
  );
}

JournalEntry _benchmarkEntry(int index) {
  final timestamp = DateTime(
    2026,
    8,
    23,
  ).subtract(Duration(minutes: (index * 7919) % 5000));
  return JournalEntry(
    id: 'benchmark-$index',
    diaryId: JournalController.defaultDiaryId,
    occurredAt: timestamp,
    createdAt: timestamp,
    updatedAt: timestamp,
    body:
        'Entry $index records a common journal memory with enough surrounding '
        'text to exercise matching, excerpt selection, highlighting, and list '
        'layout under a realistic note length. The remaining sentence adds '
        'more ordinary diary text without changing the search result.',
    photoUris: const <String>['assets/imported/images/1754742253376.png'],
  );
}

String _mib(int bytes) => (bytes / (1024 * 1024)).toStringAsFixed(2);
