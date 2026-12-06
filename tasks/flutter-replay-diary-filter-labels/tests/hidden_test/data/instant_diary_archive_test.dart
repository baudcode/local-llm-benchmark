import 'dart:io';

import 'package:archive/archive.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/instant_diary_archive.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/data/sqlite_journal_store.dart';
import 'package:photo_journal/domain/diary.dart';
import 'package:photo_journal/domain/backup_import_progress.dart';
import 'package:photo_journal/domain/journal_entry.dart';
import 'package:photo_journal/domain/journal_snapshot.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

void main() {
  late Directory sourceRoot;
  late Directory destinationRoot;

  sqfliteFfiInit();
  databaseFactory = databaseFactoryFfi;

  setUp(() async {
    sourceRoot = await Directory.systemTemp.createTemp('photo_journal_export_');
    destinationRoot = await Directory.systemTemp.createTemp(
      'photo_journal_import_',
    );
  });

  tearDown(() async {
    for (final directory in <Directory>[sourceRoot, destinationRoot]) {
      if (await directory.exists()) await directory.delete(recursive: true);
    }
  });

  Future<File> backup(int entryCount) async {
    final images = Directory('${sourceRoot.path}/images');
    await images.create(recursive: true);
    await File('${images.path}/photo.png').writeAsBytes([1, 2, 3]);
    final now = DateTime.utc(2026, 8, 19);
    return InstantDiaryArchive(
      rootDirectory: sourceRoot,
      imagesDirectory: images,
    ).exportSnapshot(
      JournalSnapshot(
        diaries: [
          Diary(id: 'daily', name: 'Daily', colorValue: 1, createdAt: now),
        ],
        entries: List.generate(
          entryCount,
          (i) => JournalEntry(
            id: 'entry-$i',
            diaryId: 'daily',
            occurredAt: now,
            createdAt: now,
            updatedAt: now,
            body: 'Entry $i',
            photoUris: const ['images/photo.png'],
          ),
        ),
      ),
    );
  }

  test(
    'older append writes no photos; replacement removes superseded photos',
    () async {
      final newer = await backup(2);
      final older = await backup(1);
      final store = await SqliteJournalStore.open(
        rootDirectory: destinationRoot,
      );
      addTearDown(store.close);
      final images = Directory('${destinationRoot.path}/images');
      final controller = JournalController(
        store: store,
        archive: InstantDiaryArchive(
          rootDirectory: destinationRoot,
          imagesDirectory: images,
        ),
      );
      addTearDown(controller.dispose);
      final progress = <BackupImportProgress>[];
      await controller.importBackup(
        newer,
        mode: BackupImportMode.replace,
        onProgress: progress.add,
      );
      expect(
        progress
            .where((p) => p.phase == BackupImportPhase.importing)
            .map((p) => p.processedNotes),
        [0, 1, 2],
      );
      expect(
        progress
            .where((p) => p.phase == BackupImportPhase.saving)
            .map((p) => p.processedNotes),
        [0, 1, 2],
      );
      expect(progress.last.phase, BackupImportPhase.finishing);
      final initialPhotos = (await images.list().toList())
          .map((f) => f.path)
          .toSet();
      final appended = await controller.importBackup(
        older,
        mode: BackupImportMode.append,
      );
      expect(appended.importedEntryCount, 0);
      expect(appended.skippedDuplicateCount, 1);
      expect(
        (await images.list().toList()).map((f) => f.path).toSet(),
        initialPhotos,
      );
      expect(controller.value.entries, hasLength(2));
      await controller.importBackup(older, mode: BackupImportMode.replace);
      expect(controller.value.entries, hasLength(1));
      expect(await images.list().length, 1);
      for (final path in initialPhotos) {
        expect(await File(path).exists(), isFalse);
      }
      expect(
        await File(
          controller.value.entries.single.photoUris.single,
        ).readAsBytes(),
        [1, 2, 3],
      );
    },
  );

  test('empty backup reports zero notes without inventing progress', () async {
    final archive = await backup(0);
    final updates = <BackupImportProgress>[];
    final importer = InstantDiaryArchive(
      rootDirectory: destinationRoot,
      imagesDirectory: Directory('${destinationRoot.path}/images'),
    );
    await importer.importArchive(archive, onProgress: updates.add);
    expect(updates, hasLength(1));
    expect(updates.single.totalNotes, 0);
    expect(updates.single.processedNotes, 0);
  });

  test('selection runs before photos are written', () async {
    final archive = await backup(2);
    final images = Directory('${destinationRoot.path}/images');
    final importer = InstantDiaryArchive(
      rootDirectory: destinationRoot,
      imagesDirectory: images,
    );
    final updates = <BackupImportProgress>[];
    final result = await importer.importArchive(
      archive,
      onProgress: updates.add,
      prepareSnapshot: (incoming) {
        expect(images.existsSync(), isFalse);
        return JournalSnapshot(diaries: incoming.diaries, entries: []);
      },
    );
    expect(result.entries, isEmpty);
    expect(await images.exists(), isFalse);
    expect(updates.map((u) => u.processedNotes), [0, 1, 2]);
    expect(updates.every((u) => u.totalNotes == 2), isTrue);
  });

  test(
    'failed database save removes new photos and keeps current photos',
    () async {
      final archive = await backup(1);
      final store = _FailingStore();
      final images = Directory('${destinationRoot.path}/images');
      final controller = JournalController(
        store: store,
        archive: InstantDiaryArchive(
          rootDirectory: destinationRoot,
          imagesDirectory: images,
        ),
      );
      addTearDown(controller.dispose);
      await controller.importBackup(archive, mode: BackupImportMode.replace);
      final original = controller.value.entries.single.photoUris.single;
      store.failSave = true;
      await expectLater(
        controller.importBackup(archive, mode: BackupImportMode.replace),
        throwsStateError,
      );
      expect(await images.list().length, 1);
      expect(await File('${destinationRoot.path}/$original').exists(), isTrue);
      expect(controller.value.entries.single.photoUris.single, original);
    },
  );

  test(
    'exports and imports the Instant Diary ZIP layout with photos',
    () async {
      final sourceImages = Directory('${sourceRoot.path}/images');
      await sourceImages.create();
      await File(
        '${sourceImages.path}/sunrise.png',
      ).writeAsBytes(<int>[1, 2, 3]);
      final now = DateTime.utc(2026, 8, 23, 9);
      final snapshot = JournalSnapshot(
        diaries: <Diary>[
          Diary(id: 'daily', name: 'Daily', colorValue: 1, createdAt: now),
        ],
        entries: <JournalEntry>[
          JournalEntry(
            id: 'entry-1',
            diaryId: 'daily',
            occurredAt: now,
            createdAt: now,
            updatedAt: now,
            body: 'A bright morning',
            photoUris: const <String>['images/sunrise.png'],
          ),
        ],
      );
      final exporter = InstantDiaryArchive(
        rootDirectory: sourceRoot,
        imagesDirectory: sourceImages,
      );

      final archive = await exporter.exportSnapshot(snapshot);

      expect(await archive.exists(), isTrue);
      final archiveEntries = ZipDecoder()
          .decodeBytes(await archive.readAsBytes())
          .files;
      expect(
        archiveEntries.map((entry) => entry.name),
        containsAll(<String>[
          'database/instant_diary_database.db',
          'images/entry-1_1.png',
        ]),
      );
      expect(archiveEntries.where((entry) => entry.isDirectory), isEmpty);
      final importer = InstantDiaryArchive(
        rootDirectory: destinationRoot,
        imagesDirectory: Directory('${destinationRoot.path}/images'),
      );
      final imported = await importer.importArchive(archive);

      expect(imported.diaries.single.name, 'Daily');
      expect(imported.entries.single.body, 'A bright morning');
      expect(imported.entries.single.photoUris, <String>[
        'images/import_entry-1_1.png',
      ]);
      expect(
        await File(
          '${destinationRoot.path}/images/import_entry-1_1.png',
        ).readAsBytes(),
        <int>[1, 2, 3],
      );
    },
  );

  test('a controller can import the ZIP it exported', () async {
    final sourceImages = Directory('${sourceRoot.path}/images');
    await sourceImages.create();
    await File('${sourceImages.path}/journal.png').writeAsBytes(<int>[4, 5]);
    final now = DateTime.utc(2026, 8, 23, 10);
    final sourceController = JournalController(
      store: MemoryJournalStore(),
      archive: InstantDiaryArchive(
        rootDirectory: sourceRoot,
        imagesDirectory: sourceImages,
      ),
      clock: () => now,
    );
    addTearDown(sourceController.dispose);

    final entry = await sourceController.createDraft();
    sourceController.updateEntry(
      entry.id,
      body: 'Export me',
      photoUris: const <String>['images/journal.png'],
    );

    final archive = await sourceController.exportBackup();
    final destinationImages = Directory('${destinationRoot.path}/images');
    final destinationStore = await SqliteJournalStore.open(
      rootDirectory: destinationRoot,
    );
    addTearDown(destinationStore.close);
    final destinationController = JournalController(
      store: destinationStore,
      archive: InstantDiaryArchive(
        rootDirectory: destinationRoot,
        imagesDirectory: destinationImages,
      ),
      clock: () => now,
    );
    addTearDown(destinationController.dispose);

    final updates = <BackupImportProgress>[];
    final result = await destinationController.importBackup(
      archive,
      mode: BackupImportMode.replace,
      onProgress: updates.add,
    );
    expect(updates.map((u) => u.phase), [
      BackupImportPhase.reading,
      BackupImportPhase.importing,
      BackupImportPhase.importing,
      BackupImportPhase.saving,
      BackupImportPhase.saving,
      BackupImportPhase.finishing,
    ]);
    for (final phase in [
      BackupImportPhase.importing,
      BackupImportPhase.saving,
    ]) {
      final notes = updates.where((u) => u.phase == phase);
      expect(notes.map((u) => u.processedNotes), [0, 1]);
      expect(notes.every((u) => u.totalNotes == 1), isTrue);
    }

    expect(result.importedEntryCount, 1);
    expect(destinationController.value.diaries.single.name, 'Everyday');
    expect(destinationController.value.entries.single.body, 'Export me');
    final importedPhotoUri =
        destinationController.value.entries.single.photoUris.single;
    expect(importedPhotoUri, startsWith('${destinationImages.path}/'));
    expect(await File(importedPhotoUri).readAsBytes(), <int>[4, 5]);
  });
}

class _FailingStore extends MemoryJournalStore {
  bool failSave = false;

  @override
  Future<void> save(JournalSnapshot snapshot) async {
    if (failSave) throw StateError('Save failed');
    await super.save(snapshot);
  }
}
