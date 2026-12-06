import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/instant_diary_archive.dart';
import 'package:photo_journal/domain/backup_import_progress.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/domain/diary.dart';
import 'package:photo_journal/domain/journal_entry.dart';
import 'package:photo_journal/domain/journal_snapshot.dart';
import 'package:photo_journal/state/journal_controller.dart';

void main() {
  late DateTime now;
  late MemoryJournalStore store;
  late JournalController controller;

  setUp(() {
    now = DateTime(2026, 8, 23, 9);
    store = MemoryJournalStore();
    controller = JournalController(
      store: store,
      clock: () => now,
      autosaveDelay: const Duration(milliseconds: 1),
    );
  });

  tearDown(() => controller.dispose());

  test('an empty draft remains transient until it has content', () async {
    final entry = await controller.createDraft();

    expect(store.saveCount, 0);
    expect(store.snapshot, isNull);
    expect(entry.isEmpty, isTrue);

    controller.updateEntry(entry.id, body: 'A real moment');
    await controller.flush();

    expect(store.snapshot!.entries.single.body, 'A real moment');
  });

  test('discarding an empty draft does not save it', () async {
    final entry = await controller.createDraft();

    controller.discardEmptyDraft(entry.id);

    expect(controller.value.entryById(entry.id), isNull);
    expect(store.snapshot, isNull);
  });

  test(
    'a draft defaults to the first imported diary when Everyday is absent',
    () async {
      store.snapshot = JournalSnapshot(
        diaries: <Diary>[
          Diary(
            id: 'imported-puzzle',
            name: 'Puzzle',
            colorValue: 0xFFDB6D98,
            createdAt: now,
          ),
        ],
        entries: const [],
      );
      await controller.initialize();

      final entry = await controller.createDraft();

      controller.updateEntry(entry.id, body: 'Puzzle night');
      await controller.flush();

      expect(entry.diaryId, 'imported-puzzle');
      expect(store.snapshot!.entries.single.diaryId, 'imported-puzzle');
    },
  );

  test(
    'a draft skips archived imported diaries when choosing its fallback',
    () async {
      store.snapshot = JournalSnapshot(
        diaries: <Diary>[
          Diary(
            id: 'past',
            name: 'Past',
            colorValue: 0xFFDB6D98,
            createdAt: now,
            isArchived: true,
          ),
          Diary(
            id: 'current',
            name: 'Current',
            colorValue: 0xFFDB6D98,
            createdAt: now,
          ),
        ],
        entries: const [],
      );
      await controller.initialize();

      final entry = await controller.createDraft();

      expect(entry.diaryId, 'current');
      expect(
        () => controller.createDraft(diaryId: 'past'),
        throwsArgumentError,
      );
    },
  );

  test('entry changes autosave and timeline sorts by capture time', () async {
    final morning = await controller.createDraft(
      occurredAt: DateTime(2026, 8, 22, 8),
    );
    final evening = await controller.createDraft(
      occurredAt: DateTime(2026, 8, 22, 20),
    );

    now = now.add(const Duration(minutes: 2));
    controller.updateEntry(morning.id, body: 'Morning walk');
    await controller.flush();

    expect(store.snapshot!.entries.first.body, 'Morning walk');
    expect(controller.value.visibleEntries.map((entry) => entry.id), <String>[
      evening.id,
      morning.id,
    ]);
  });

  test('soft delete can be restored', () async {
    final entry = await controller.createDraft();
    controller.updateEntry(entry.id, body: 'Restore me');

    controller.deleteEntry(entry.id);
    expect(controller.value.visibleEntries, isEmpty);
    expect(controller.value.trashedEntries.single.id, entry.id);

    controller.restoreEntry(entry.id);
    expect(controller.value.visibleEntries.single.id, entry.id);
    expect(controller.value.trashedEntries, isEmpty);
  });

  test('deleting a diary can move its entries without data loss', () async {
    final travel = controller.createDiary('Travel');
    final entry = await controller.createDraft(diaryId: travel.id);
    controller.updateEntry(entry.id, body: 'Move me');

    controller.deleteDiary(
      travel.id,
      disposition: DiaryEntryDisposition.move,
      destinationDiaryId: JournalController.defaultDiaryId,
    );

    expect(controller.value.diaryById(travel.id), isNull);
    expect(
      controller.value.entryById(entry.id)!.diaryId,
      JournalController.defaultDiaryId,
    );
    expect(controller.value.entryById(entry.id)!.isDeleted, isFalse);
  });

  test(
    'normal edits use incremental changes instead of snapshot saves',
    () async {
      final incrementalStore = _IncrementalStore();
      final incrementalController = JournalController(
        store: incrementalStore,
        clock: () => now,
      );
      addTearDown(incrementalController.dispose);

      final entry = await incrementalController.createDraft();
      incrementalController.updateEntry(
        entry.id,
        body: 'Only this row changed',
      );
      await incrementalController.flush();

      expect(incrementalStore.snapshotSaveCount, 0);
      expect(incrementalStore.changes, hasLength(1));
      expect(
        incrementalStore.changes.last.entriesToUpsert.single.body,
        'Only this row changed',
      );
    },
  );

  test(
    'appending a backup keeps existing entries and skips duplicates',
    () async {
      final occurredAt = DateTime(2026, 8, 20, 10);
      final diary = Diary(
        id: 'work',
        name: 'Work',
        colorValue: 0xFFDB6D98,
        createdAt: now,
      );
      final existing = JournalEntry(
        id: 'instant_1',
        diaryId: diary.id,
        occurredAt: occurredAt,
        createdAt: occurredAt,
        updatedAt: occurredAt,
        body: 'Stand-up notes',
      );
      store.snapshot = JournalSnapshot(
        diaries: <Diary>[diary],
        entries: <JournalEntry>[existing],
      );
      await controller.initialize();
      final archive = _ArchiveWithSnapshot(
        JournalSnapshot(
          diaries: <Diary>[diary],
          entries: <JournalEntry>[
            existing,
            JournalEntry(
              id: 'instant_2',
              diaryId: diary.id,
              occurredAt: occurredAt.add(const Duration(hours: 1)),
              createdAt: occurredAt.add(const Duration(hours: 1)),
              updatedAt: occurredAt.add(const Duration(hours: 1)),
              body: 'Release retrospective',
            ),
          ],
        ),
      );
      final importingController = JournalController(
        store: store,
        archive: archive,
        clock: () => now,
      );
      addTearDown(importingController.dispose);
      await importingController.initialize();

      final result = await importingController.importBackup(
        File('unused.zip'),
        mode: BackupImportMode.append,
      );

      expect(result.importedEntryCount, 1);
      expect(result.skippedDuplicateCount, 1);
      expect(
        importingController.value.entries.map((entry) => entry.id),
        containsAll(<String>['instant_1', 'instant_2']),
      );
      expect(store.snapshot!.entries, hasLength(2));
    },
  );

  test('replacing a backup discards current entries', () async {
    final existing = await controller.createDraft();
    controller.updateEntry(existing.id, body: 'Current journal');
    await controller.flush();
    final diary = Diary(
      id: 'backup',
      name: 'Backup',
      colorValue: 0xFF806BFF,
      createdAt: now,
    );
    final archive = _ArchiveWithSnapshot(
      JournalSnapshot(
        diaries: <Diary>[diary],
        entries: <JournalEntry>[
          JournalEntry(
            id: 'backup_1',
            diaryId: diary.id,
            occurredAt: now,
            createdAt: now,
            updatedAt: now,
            body: 'Restored journal',
          ),
        ],
      ),
    );
    final importingController = JournalController(
      store: store,
      archive: archive,
      clock: () => now,
    );
    addTearDown(importingController.dispose);
    await importingController.initialize();

    final result = await importingController.importBackup(
      File('unused.zip'),
      mode: BackupImportMode.replace,
    );

    expect(result.importedEntryCount, 1);
    expect(result.skippedDuplicateCount, 0);
    expect(importingController.value.entries.single.body, 'Restored journal');
  });
}

class _ArchiveWithSnapshot extends InstantDiaryArchive {
  _ArchiveWithSnapshot(this.snapshot)
    : super(
        rootDirectory: Directory.systemTemp,
        imagesDirectory: Directory.systemTemp,
      );

  final JournalSnapshot snapshot;

  @override
  Future<JournalSnapshot> importArchive(
    File archive, {
    JournalSnapshot Function(JournalSnapshot)? prepareSnapshot,
    void Function(BackupImportProgress)? onProgress,
  }) async => prepareSnapshot?.call(snapshot) ?? snapshot;
}

class _IncrementalStore extends JournalStore {
  final List<JournalChanges> changes = <JournalChanges>[];
  int snapshotSaveCount = 0;

  @override
  Future<JournalSnapshot?> load() async => null;

  @override
  Future<void> save(JournalSnapshot snapshot) async {
    snapshotSaveCount += 1;
  }

  @override
  Future<void> applyChanges(JournalChanges changes) async {
    this.changes.add(changes);
  }
}
