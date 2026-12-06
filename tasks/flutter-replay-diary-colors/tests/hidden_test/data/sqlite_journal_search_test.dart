import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/sqlite_journal_store.dart';
import 'package:photo_journal/domain/diary.dart';
import 'package:photo_journal/domain/journal_entry.dart';
import 'package:photo_journal/domain/journal_snapshot.dart';
import 'package:photo_journal/features/search/journal_search_query.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

void main() {
  sqfliteFfiInit();
  databaseFactory = databaseFactoryFfi;

  test(
    'indexed search handles spaces and requires every word prefix',
    () async {
      final root = await Directory.systemTemp.createTemp(
        'journal_search_test_',
      );
      addTearDown(() => root.delete(recursive: true));
      final store = await SqliteJournalStore.open(rootDirectory: root);
      addTearDown(store.close);
      final timestamp = DateTime(2026, 10, 29);
      await store.save(
        JournalSnapshot(
          diaries: <Diary>[
            Diary(
              id: 'daily',
              name: 'Daily',
              colorValue: 1,
              createdAt: timestamp,
            ),
          ],
          entries: <JournalEntry>[
            for (final body in <String>[
              'No Smoking',
              'No Parking',
              'Smoking area',
              'Smoking is no longer allowed',
            ])
              JournalEntry(
                id: body,
                diaryId: 'daily',
                occurredAt: timestamp,
                createdAt: timestamp,
                updatedAt: timestamp,
                body: body,
              ),
          ],
        ),
      );

      for (final query in <String>['No', 'No ', '  NO  ']) {
        final matches = await store.searchEntries(
          terms: parseJournalSearchTerms(query),
        );
        expect(
          matches.map((entry) => entry.body),
          unorderedEquals(<String>[
            'No Smoking',
            'No Parking',
            'Smoking is no longer allowed',
          ]),
          reason: query,
        );
      }
      for (final query in <String>[
        'No S',
        'No Smoki',
        'No Smoking',
        '  NO   SMOKI  ',
        'No\tSmoki',
        'No\u00a0Smoki',
      ]) {
        final matches = await store.searchEntries(
          terms: parseJournalSearchTerms(query),
        );
        expect(
          matches.map((entry) => entry.body),
          unorderedEquals(<String>[
            'No Smoking',
            'Smoking is no longer allowed',
          ]),
          reason: query,
        );
      }
    },
  );
}
