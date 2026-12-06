import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/json_file_journal_store.dart';
import 'package:photo_journal/domain/diary.dart';
import 'package:photo_journal/domain/journal_entry.dart';
import 'package:photo_journal/domain/journal_snapshot.dart';

void main() {
  late Directory temporaryDirectory;
  late JsonFileJournalStore store;

  setUp(() async {
    temporaryDirectory = await Directory.systemTemp.createTemp(
      'photo_journal_store_test_',
    );
    store = JsonFileJournalStore(
      File('${temporaryDirectory.path}/journal.json'),
    );
  });

  tearDown(() async {
    if (await temporaryDirectory.exists()) {
      await temporaryDirectory.delete(recursive: true);
    }
  });

  test('returns null before the first save', () async {
    expect(await store.load(), isNull);
  });

  test('atomically persists and restores a snapshot', () async {
    final now = DateTime(2026, 8, 23, 9);
    final snapshot = JournalSnapshot(
      diaries: <Diary>[
        Diary(id: 'daily', name: 'Daily', colorValue: 1, createdAt: now),
      ],
      entries: <JournalEntry>[
        JournalEntry(
          id: 'entry',
          diaryId: 'daily',
          occurredAt: now,
          createdAt: now,
          updatedAt: now,
          body: 'A safe memory',
        ),
      ],
    );

    await store.save(snapshot);
    await store.save(snapshot);
    final restored = await store.load();

    expect(restored!.entries.single.body, 'A safe memory');
    expect(
      File('${temporaryDirectory.path}/journal.json.writing').existsSync(),
      isFalse,
    );
    expect(
      File('${temporaryDirectory.path}/journal.json.backup').existsSync(),
      isFalse,
    );
  });
}
