import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/domain/journal_entry.dart';
import 'package:photo_journal/features/search/journal_search_screen.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:provider/provider.dart';

void main() {
  testWidgets('keeps matches while typing spaces and a partial second word', (
    tester,
  ) async {
    final controller = _controllerWithEntries(<JournalEntry>[
      _entry('no-smoking', 'No Smoking', hour: 10),
      _entry('no-parking', 'No Parking', hour: 9),
      _entry('smoking', 'Smoking area', hour: 8),
    ]);
    addTearDown(controller.dispose);
    await tester.pumpWidget(_app(controller, const JournalSearchScreen()));

    for (final query in <String>['No', 'No ', 'No  ']) {
      await _enterSearch(tester, query);
      expect(find.text('2 results'), findsOneWidget, reason: query);
      expect(
        find.byKey(const ValueKey<String>('journal-search-result-no-smoking')),
        findsOneWidget,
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
      await _enterSearch(tester, query);
      expect(find.text('1 result'), findsOneWidget, reason: query);
      expect(
        find.byKey(const ValueKey<String>('journal-search-result-no-smoking')),
        findsOneWidget,
        reason: query,
      );
    }
  });

  testWidgets('searches note text case-insensitively using every term', (
    tester,
  ) async {
    final coffee = _entry(
      'coffee',
      'Coffee beside the lake',
      hour: 10,
      photoUris: const <String>['/missing/coffee.jpg'],
    );
    final train = _entry('train', 'Late COFFEE on the train', hour: 9);
    final unrelated = _entry('other', 'A morning walk', hour: 8);
    final photoOnly = _entry('photo', '', hour: 7);
    final controller = _controllerWithEntries(<JournalEntry>[
      coffee,
      train,
      unrelated,
      photoOnly,
    ]);
    addTearDown(controller.dispose);
    JournalEntry? tappedEntry;

    await tester.pumpWidget(
      _app(
        controller,
        JournalSearchScreen(onEntryTap: (entry) => tappedEntry = entry),
      ),
    );

    expect(find.text('Search 3 notes'), findsOneWidget);
    await _enterSearch(tester, 'coffee');

    expect(find.text('2 results'), findsOneWidget);
    expect(find.text('Coffee beside the lake'), findsOneWidget);
    expect(find.text('Late COFFEE on the train'), findsOneWidget);
    expect(find.text('A morning walk'), findsNothing);
    expect(
      find.byKey(const ValueKey<String>('journal-search-thumbnail-coffee')),
      findsOneWidget,
    );
    expect(
      tester
          .getSize(
            find.byKey(const ValueKey<String>('journal-search-result-coffee')),
          )
          .height,
      lessThanOrEqualTo(60),
    );

    await _enterSearch(tester, '  coffee   TRAIN ');

    expect(find.text('1 result'), findsOneWidget);
    expect(find.text('Coffee beside the lake'), findsNothing);
    await tester.tap(
      find.byKey(const ValueKey<String>('journal-search-result-train')),
    );
    expect(tappedEntry, same(train));
  });

  testWidgets('centers the excerpt on the match and highlights it', (
    tester,
  ) async {
    const before =
        'A long beginning that is deliberately hidden from this compact row. ';
    const after =
        ' This trailing text is also deliberately longer than the compact row.';
    final entry = _entry('centered', '${before}NeEdLe$after', hour: 10);
    final controller = _controllerWithEntries(<JournalEntry>[entry]);
    addTearDown(controller.dispose);

    await tester.pumpWidget(_app(controller, const JournalSearchScreen()));
    await _enterSearch(tester, 'needle');

    final excerptFinder = find.descendant(
      of: find.byKey(const ValueKey<String>('journal-search-excerpt-centered')),
      matching: find.byType(Text),
    );
    final excerptWidget = tester.widget<Text>(excerptFinder);
    final excerpt = excerptWidget.textSpan!.toPlainText();
    final matchStart = excerpt.toLowerCase().indexOf('needle');
    expect(matchStart, greaterThan(0));
    expect(excerpt.startsWith('…'), isTrue);
    expect(excerpt.endsWith('…'), isTrue);

    final leftContextLength = matchStart - 1;
    final rightContextLength = excerpt.length - 1 - (matchStart + 6);
    expect(leftContextLength, rightContextLength);

    final spans = (excerptWidget.textSpan! as TextSpan).children!
        .whereType<TextSpan>();
    expect(
      spans.any(
        (span) => span.text == 'NeEdLe' && span.style?.backgroundColor != null,
      ),
      isTrue,
    );
  });

  testWidgets('keeps matches visible at either end of a long note', (
    tester,
  ) async {
    final first = _entry(
      'first',
      'StartMatch followed by enough words to overflow a compact search row',
      hour: 10,
    );
    final last = _entry(
      'last',
      'Enough leading words to overflow a compact search row before EndMatch',
      hour: 9,
    );
    final controller = _controllerWithEntries(<JournalEntry>[first, last]);
    addTearDown(controller.dispose);

    await tester.pumpWidget(_app(controller, const JournalSearchScreen()));

    await _enterSearch(tester, 'startmatch');
    expect(_excerptText(tester, 'first'), startsWith('StartMatch'));

    await _enterSearch(tester, 'endmatch');
    expect(_excerptText(tester, 'last'), endsWith('EndMatch'));
  });

  testWidgets('limits results to the selected diary and can change scope', (
    tester,
  ) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    final travel = controller.createDiary('Travel');
    final everydayEntry = _entry('everyday', 'Golden sunset', hour: 10);
    final travelEntry = _entry(
      'travel',
      'Sunset over Lisbon',
      hour: 9,
      diaryId: travel.id,
    );
    controller.value = controller.value.copyWith(
      entries: <JournalEntry>[everydayEntry, travelEntry],
    );
    controller.selectDiary(travel.id);

    await tester.pumpWidget(_app(controller, const JournalSearchScreen()));
    expect(find.text('Searching in Travel'), findsOneWidget);

    await _enterSearch(tester, 'sunset');
    expect(find.text('Sunset over Lisbon'), findsOneWidget);
    expect(find.text('Golden sunset'), findsNothing);

    await tester.tap(find.byKey(const ValueKey<String>('diary-filter')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('All').last);
    await tester.pumpAndSettle();
    await tester.pump(const Duration(milliseconds: 121));
    await tester.pump();

    expect(find.text('Searching in all diaries'), findsOneWidget);
    expect(find.text('Sunset over Lisbon'), findsOneWidget);
    expect(find.text('Golden sunset'), findsOneWidget);
  });

  testWidgets('loads matching notes in pages while scrolling', (tester) async {
    final entries = List<JournalEntry>.generate(
      140,
      (index) =>
          _entry('paged-$index', 'Paged result $index', hour: index % 24),
    );
    final controller = _controllerWithEntries(entries);
    addTearDown(controller.dispose);

    await tester.pumpWidget(_app(controller, const JournalSearchScreen()));
    await _enterSearch(tester, 'paged');
    expect(find.text('100+ results'), findsOneWidget);

    await tester.drag(
      find.byKey(const ValueKey<String>('journal-search-results')),
      const Offset(0, -10000),
    );
    await tester.pump();
    await tester.pumpAndSettle();
    await tester.drag(
      find.byKey(const ValueKey<String>('journal-search-results')),
      const Offset(0, 10000),
    );
    await tester.pumpAndSettle();

    expect(find.text('140 results'), findsOneWidget);
  });
}

Future<void> _enterSearch(WidgetTester tester, String query) async {
  await tester.enterText(
    find.byKey(const ValueKey<String>('journal-search-field')),
    query,
  );
  await tester.pump();
  await tester.pump(const Duration(milliseconds: 121));
  await tester.pump();
}

Widget _app(JournalController controller, Widget home) {
  return ChangeNotifierProvider<JournalController>.value(
    value: controller,
    child: MaterialApp(home: home),
  );
}

String _excerptText(WidgetTester tester, String entryId) {
  final finder = find.descendant(
    of: find.byKey(ValueKey<String>('journal-search-excerpt-$entryId')),
    matching: find.byType(Text),
  );
  return tester.widget<Text>(finder).textSpan!.toPlainText();
}

JournalController _controllerWithEntries(List<JournalEntry> entries) {
  final controller = JournalController(store: MemoryJournalStore());
  controller.value = controller.value.copyWith(entries: entries);
  return controller;
}

JournalEntry _entry(
  String id,
  String body, {
  required int hour,
  String diaryId = JournalController.defaultDiaryId,
  List<String> photoUris = const <String>[],
}) {
  final occurredAt = DateTime(2026, 8, 20, hour);
  return JournalEntry(
    id: id,
    diaryId: diaryId,
    occurredAt: occurredAt,
    createdAt: occurredAt,
    updatedAt: occurredAt,
    body: body,
    photoUris: photoUris,
  );
}
