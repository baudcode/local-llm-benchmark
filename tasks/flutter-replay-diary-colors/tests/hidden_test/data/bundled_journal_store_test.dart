import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/bundled_journal_store.dart';
import 'package:photo_journal/domain/diary.dart';
import 'package:photo_journal/domain/journal_snapshot.dart';

void main() {
  test('loads its bundled snapshot once and keeps session edits', () async {
    final now = DateTime(2026, 8, 19, 12);
    final bundled = JournalSnapshot(
      diaries: <Diary>[
        Diary(id: '2026', name: '2026', colorValue: 1, createdAt: now),
      ],
      entries: const [],
    );
    final bundle = _StringAssetBundle(<String, String>{
      'journal.json': jsonEncode(bundled.toJson()),
    });
    final store = BundledJournalStore(
      bundle: bundle,
      assetPath: 'journal.json',
    );

    final loaded = await store.load();
    expect(loaded!.diaries.single.name, '2026');

    final edited = JournalSnapshot(
      diaries: <Diary>[loaded.diaries.single.copyWith(name: 'This year')],
      entries: const [],
    );
    await store.save(edited);

    expect((await store.load())!.diaries.single.name, 'This year');
    expect(bundle.loadCount, 1);
  });
}

class _StringAssetBundle extends CachingAssetBundle {
  _StringAssetBundle(this.assets);

  final Map<String, String> assets;
  int loadCount = 0;

  @override
  Future<ByteData> load(String key) async {
    loadCount += 1;
    final bytes = Uint8List.fromList(utf8.encode(assets[key]!));
    return ByteData.sublistView(bytes);
  }
}
