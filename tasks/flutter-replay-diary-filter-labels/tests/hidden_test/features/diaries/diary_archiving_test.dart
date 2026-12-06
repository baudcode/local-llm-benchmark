import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/domain/diary.dart';
import 'package:photo_journal/domain/journal_entry.dart';
import 'package:photo_journal/domain/journal_snapshot.dart';
import 'package:photo_journal/features/diaries/diary_filter_action.dart';
import 'package:photo_journal/features/diaries/diary_manager_screen.dart';
import 'package:photo_journal/features/timeline/timeline_screen.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:provider/provider.dart';

const _workId = 'diary-work';
const _oldId = 'diary-old';

void main() {
  group('state', () {
    test('archiving hides the diary and its entries from the feed', () {
      final controller = _controller();
      addTearDown(controller.dispose);

      expect(controller.value.visibleEntries, hasLength(2));
      expect(controller.value.activeDiaries, hasLength(2));

      controller.setDiaryArchived(_oldId, true);

      expect(controller.value.activeDiaries.map((d) => d.id), <String>[_workId]);
      expect(controller.value.archivedDiaries.map((d) => d.id), <String>[
        _oldId,
      ]);
      expect(
        controller.value.visibleEntries.map((e) => e.id),
        <String>['entry-work'],
      );
      // Nothing was deleted.
      expect(controller.value.entries, hasLength(2));
      expect(controller.value.diaries, hasLength(2));
    });

    test('archived entries stay out of the calendar day index', () {
      final controller = _controller();
      addTearDown(controller.dispose);
      final day = DateTime(2026, 8, 20);

      expect(controller.value.entriesForDay(day), hasLength(1));
      controller.setDiaryArchived(_oldId, true);
      expect(controller.value.entriesForDay(day), isEmpty);
    });

    test('unarchiving brings the diary and its entries back', () {
      final controller = _controller();
      addTearDown(controller.dispose);

      controller.setDiaryArchived(_oldId, true);
      controller.setDiaryArchived(_oldId, false);

      expect(controller.value.activeDiaries, hasLength(2));
      expect(controller.value.visibleEntries, hasLength(2));
    });

    test('the last open diary cannot be archived', () {
      final controller = _controller();
      addTearDown(controller.dispose);

      controller.setDiaryArchived(_oldId, true);
      controller.setDiaryArchived(_workId, true);

      expect(controller.value.activeDiaries, hasLength(1));
      expect(controller.value.diaryById(_workId)!.isArchived, isFalse);
    });

    test('archiving the filtered diary falls back to all diaries', () {
      final controller = _controller();
      addTearDown(controller.dispose);

      controller.selectDiary(_oldId);
      expect(controller.value.selectedDiaryId, _oldId);

      controller.setDiaryArchived(_oldId, true);

      expect(controller.value.selectedDiaryId, isNull);
      expect(controller.value.visibleEntries, hasLength(1));
    });

    test('an archived diary cannot be selected as a filter', () {
      final controller = _controller();
      addTearDown(controller.dispose);

      controller.setDiaryArchived(_oldId, true);
      controller.selectDiary(_oldId);

      expect(controller.value.selectedDiaryId, isNull);
    });
  });

  group('persistence', () {
    test('the archived flag round-trips through JSON', () {
      final diary = Diary(
        id: 'd',
        name: 'Kept',
        colorValue: 0xFF112233,
        createdAt: DateTime(2026, 3, 4),
        isArchived: true,
      );
      expect(Diary.fromJson(diary.toJson()).isArchived, isTrue);
    });

    test('journals written before archiving load as open', () {
      final legacy = <String, Object?>{
        'id': 'd',
        'name': 'Old',
        'colorValue': 0xFF112233,
        'createdAt': DateTime(2026, 3, 4).toIso8601String(),
      };
      expect(Diary.fromJson(legacy).isArchived, isFalse);
    });

    test('archived diaries and their entries are still exported', () async {
      final controller = _controller();
      addTearDown(controller.dispose);

      controller.setDiaryArchived(_oldId, true);
      await controller.flush();

      // Export ships the whole journal, not the filtered feed.
      final snapshot = JournalSnapshot(
        diaries: controller.value.diaries,
        entries: controller.value.entries,
      );
      expect(snapshot.diaries.map((d) => d.id), containsAll(<String>[
        _workId,
        _oldId,
      ]));
      expect(snapshot.entries.map((e) => e.id), containsAll(<String>[
        'entry-work',
        'entry-old',
      ]));
      expect(
        snapshot.diaries.firstWhere((d) => d.id == _oldId).isArchived,
        isTrue,
      );
    });
  });

  group('search', () {
    test('archived entries stay out of in-memory search', () async {
      final controller = _controller();
      addTearDown(controller.dispose);

      expect(
        (await controller.searchEntries(<String>['moment'])).map((e) => e.id),
        containsAll(<String>['entry-work', 'entry-old']),
      );

      controller.setDiaryArchived(_oldId, true);

      final results = await controller.searchEntries(<String>['moment']);
      expect(results.map((e) => e.id), <String>['entry-work']);
    });

    test('archived entries stay out of indexed search', () async {
      final store = _IndexedStore();
      final controller = _controller(store: store);
      addTearDown(controller.dispose);
      // The store-backed path reads the persisted snapshot, so give it one.
      store.snapshot = JournalSnapshot(
        diaries: controller.value.diaries,
        entries: controller.value.entries,
      );

      expect(
        (await controller.searchEntries(<String>['moment'])).map((e) => e.id),
        containsAll(<String>['entry-work', 'entry-old']),
      );

      controller.setDiaryArchived(_oldId, true);
      await controller.flush();

      final results = await controller.searchEntries(<String>['moment']);
      expect(results.map((e) => e.id), <String>['entry-work']);
    });
  });

  group('ui', () {
    testWidgets('the filter menu drops archived diaries', (tester) async {
      final controller = _controller();
      addTearDown(controller.dispose);
      controller.setDiaryArchived(_oldId, true);

      await tester.pumpWidget(
        ChangeNotifierProvider<JournalController>.value(
          value: controller,
          child: const MaterialApp(
            home: Scaffold(body: Center(child: DiaryFilterAction())),
          ),
        ),
      );
      await tester.pumpAndSettle(const Duration(seconds: 1));

      await tester.tap(find.byKey(const ValueKey<String>('diary-filter')));
      await tester.pumpAndSettle();

      expect(find.text('All'), findsWidgets);
      expect(find.text('Work'), findsOneWidget);
      expect(find.text('Old'), findsNothing);
    });

    testWidgets('the timeline drops entries of an archived diary', (
      tester,
    ) async {
      tester.view.physicalSize = const Size(1200, 4000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      final controller = _controller();
      addTearDown(controller.dispose);

      await tester.pumpWidget(
        ChangeNotifierProvider<JournalController>.value(
          value: controller,
          child: MaterialApp(
            home: TimelineScreen(
              photoBuilder: (context, uri) =>
                  const ColoredBox(color: Color(0xFF222222)),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('A work moment'), findsOneWidget);
      expect(find.text('An old moment'), findsOneWidget);

      controller.setDiaryArchived(_oldId, true);
      await tester.pumpAndSettle(const Duration(seconds: 1));

      expect(find.text('A work moment'), findsOneWidget);
      expect(find.text('An old moment'), findsNothing);
    });

    testWidgets('the Diaries screen still lists an archived diary', (
      tester,
    ) async {
      final controller = _controller();
      addTearDown(controller.dispose);
      controller.setDiaryArchived(_oldId, true);

      await tester.pumpWidget(
        ChangeNotifierProvider<JournalController>.value(
          value: controller,
          child: const MaterialApp(home: DiaryManagerScreen()),
        ),
      );
      await tester.pumpAndSettle(const Duration(seconds: 1));

      expect(find.text('Work'), findsOneWidget);
      expect(find.text('Old'), findsOneWidget);
      expect(
        find.byKey(const ValueKey<String>('diary-archived-badge-$_oldId')),
        findsOneWidget,
      );
      expect(find.textContaining('Archived'), findsOneWidget);
    });

    testWidgets('the Diaries screen can archive and unarchive', (tester) async {
      final controller = _controller();
      addTearDown(controller.dispose);

      await tester.pumpWidget(
        ChangeNotifierProvider<JournalController>.value(
          value: controller,
          child: const MaterialApp(home: DiaryManagerScreen()),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(
        find.byKey(const ValueKey<String>('diary-actions-$_oldId')),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.text('Archive'));
      await tester.pumpAndSettle(const Duration(seconds: 1));

      expect(controller.value.diaryById(_oldId)!.isArchived, isTrue);

      await tester.tap(
        find.byKey(const ValueKey<String>('diary-actions-$_oldId')),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.text('Unarchive'));
      await tester.pumpAndSettle(const Duration(seconds: 1));

      expect(controller.value.diaryById(_oldId)!.isArchived, isFalse);
    });
  });
}

/// Reports indexed search so the controller takes the store-backed path, while
/// reusing the base implementation that honours [excludedDiaryIds].
class _IndexedStore extends MemoryJournalStore {
  @override
  bool get hasIndexedSearch => true;
}

JournalController _controller({MemoryJournalStore? store}) {
  final created = DateTime(2026, 1, 1);
  final backing =
      store ??
      MemoryJournalStore(
        JournalSnapshot(
          diaries: <Diary>[
            Diary(
              id: _workId,
              name: 'Work',
              colorValue: 0xFF2196F3,
              createdAt: created,
            ),
            Diary(
              id: _oldId,
              name: 'Old',
              colorValue: 0xFFE91E63,
              createdAt: created,
            ),
          ],
          entries: const <JournalEntry>[],
        ),
      );
  final controller = JournalController(store: backing);
  controller.value = controller.value.copyWith(
    diaries: <Diary>[
      Diary(
        id: _workId,
        name: 'Work',
        colorValue: 0xFF2196F3,
        createdAt: created,
      ),
      Diary(
        id: _oldId,
        name: 'Old',
        colorValue: 0xFFE91E63,
        createdAt: created,
      ),
    ],
    entries: <JournalEntry>[
      _entry('entry-work', _workId, 'A work moment', DateTime(2026, 8, 21, 9)),
      _entry('entry-old', _oldId, 'An old moment', DateTime(2026, 8, 20, 9)),
    ],
  );
  return controller;
}

JournalEntry _entry(String id, String diaryId, String body, DateTime when) {
  return JournalEntry(
    id: id,
    diaryId: diaryId,
    occurredAt: when,
    createdAt: when,
    updatedAt: when,
    body: body,
    photoUris: const <String>['a.png'],
  );
}
