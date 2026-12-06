import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/domain/diary.dart';
import 'package:photo_journal/domain/journal_entry.dart';
import 'package:photo_journal/domain/journal_snapshot.dart';

void main() {
  test('snapshot round-trips through its open JSON representation', () {
    final now = DateTime(2026, 8, 23, 9, 30);
    final snapshot = JournalSnapshot(
      diaries: <Diary>[
        Diary(id: 'd1', name: 'Travel', colorValue: 42, createdAt: now),
      ],
      entries: <JournalEntry>[
        JournalEntry(
          id: 'e1',
          diaryId: 'd1',
          occurredAt: now,
          createdAt: now,
          updatedAt: now,
          body: 'Train to Berlin',
          photoUris: const <String>['photos/train.jpg'],
        ),
      ],
    );

    final restored = JournalSnapshot.fromJson(snapshot.toJson());

    expect(restored.diaries.single.name, 'Travel');
    expect(restored.entries.single.body, 'Train to Berlin');
    expect(restored.entries.single.photoUris, <String>['photos/train.jpg']);
  });
}
