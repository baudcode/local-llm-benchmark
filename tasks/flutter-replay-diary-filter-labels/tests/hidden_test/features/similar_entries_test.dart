import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/app/settings_screen.dart';
import 'package:photo_journal/domain/diary.dart';
import 'package:photo_journal/domain/journal_entry.dart';
import 'package:photo_journal/domain/journal_snapshot.dart';
import 'package:photo_journal/features/entry/entry_editor_screen.dart';
import 'package:photo_journal/features/similar/entry_measurement.dart';
import 'package:photo_journal/features/similar/similar_entries_screen.dart';
import 'package:photo_journal/features/similar/progress_chart.dart';
import 'package:provider/provider.dart';
import 'package:photo_journal/state/journal_controller.dart';

const puzzle = 'Ravensburger Puzzle "Cute Kawaii Chaos"';
const template = '%s\n%d Teile\n%time';

JournalEntry entry(
  String id,
  String body, {
  String diary = 'puzzles',
  int day = 1,
}) => JournalEntry(
  id: id,
  diaryId: diary,
  body: body,
  createdAt: DateTime(2026, 10, day),
  occurredAt: DateTime(2026, 9, 30),
  updatedAt: DateTime(2026, 10, day),
);

void main() {
  test(
    'detects editable templates while preserving entry separators and labels',
    () {
      for (final (body, expected) in <(String, String)>[
        ('This is me\n11:12', '%s\n%time'),
        ('$puzzle\n500 Teile\n1d 11:12:90', template),
        ('Running 00:25:30 5', '%s %time %d'),
        ('Just text', '%s'),
      ]) {
        expect(EntryMeasurement.detectFormat(body), expected);
      }
      expect(EntryMeasurement.detectFormat(''), isNull);
      expect(EntryMeasurement.detectFormat('11:12'), isNull);
    },
  );

  testWidgets(
    'Automatic fills the detected template and Apply saves only the entry diary',
    (tester) async {
      final source = entry('source', '$puzzle\n500 Teile\n11:12');
      final controller = await _controller(<JournalEntry>[
        source,
        entry('other-entry', 'Other note | 15:00', diary: 'other'),
      ]);
      addTearDown(controller.dispose);
      await controller.setSimilarityFormat('other', '%s | %time');
      await tester.pumpWidget(
        _app(controller, SimilarEntriesScreen(sourceId: source.id)),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('configure-similar-format')));
      await tester.pumpAndSettle();
      await tester.enterText(
        find.byKey(const Key('similar-format-field')),
        'Wrong %s',
      );
      await tester.tap(find.byKey(const Key('detect-entry-format')));
      await tester.pump();
      expect(
        tester
            .widget<TextFormField>(
              find.byKey(const Key('similar-format-field')),
            )
            .controller!
            .text,
        template,
      );
      await tester.tap(find.byKey(const Key('save-similar-format')));
      await tester.pumpAndSettle();
      expect(controller.value.similarityFormatFor('puzzles'), template);
      expect(controller.value.similarityFormatFor('other'), '%s | %time');
      controller.setShowEntryTime(true);
      final restarted = JournalController(store: testStore!);
      addTearDown(restarted.dispose);
      await restarted.initialize();
      expect(restarted.value.similarityFormatFor('puzzles'), template);
      expect(restarted.value.similarityFormatFor('other'), '%s | %time');
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pumpWidget(
        _app(restarted, const SimilarEntriesScreen(sourceId: 'other-entry')),
      );
      await tester.pumpAndSettle();
      expect(find.text('1 matching entries in Other'), findsOneWidget);
      expect(find.text('Other note'), findsOneWidget);
    },
  );
  testWidgets(
    'format help explains supported fields and simple elapsed-time template matches all duration forms',
    (tester) async {
      final source = entry('source', 'This is me\n11:12');
      final controller = await _controller(<JournalEntry>[
        source,
        entry('long', 'This is me\n00:11:12'),
        entry('days', 'This is me\n1d 11:12:90'),
      ]);
      addTearDown(controller.dispose);
      await tester.pumpWidget(
        _app(controller, SimilarEntriesScreen(sourceId: source.id)),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('configure-similar-format')));
      await tester.pumpAndSettle();
      expect(find.text('Puzzle format'), findsNothing);
      expect(find.text('Text + elapsed time'), findsNothing);
      await tester.tap(find.byKey(const Key('detect-entry-format')));
      await tester.pump();
      expect(
        tester
            .widget<TextFormField>(
              find.byKey(const Key('similar-format-field')),
            )
            .controller!
            .text,
        '%s\n%time',
      );
      await tester.ensureVisible(find.byKey(const Key('format-help')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('format-help')));
      await tester.pumpAndSettle();
      expect(find.text('Supported fields'), findsOneWidget);
      expect(
        find.textContaining('%f(weight), %f(distance)', findRichText: true),
        findsOneWidget,
      );
      for (final description in [
        '%i = a signed whole number',
        '%bool = true/false',
        '%skip = ignored text',
      ]) {
        expect(
          find.textContaining(description, findRichText: true),
          findsOneWidget,
        );
      }
      expect(
        find.textContaining('%f = a floating-point number', findRichText: true),
        findsOneWidget,
      );
      expect(
        find.textContaining('%dd = two-digit day', findRichText: true),
        findsOneWidget,
      );
      expect(
        find.textContaining('1d 11:12:90.123', findRichText: true),
        findsOneWidget,
      );
      expect(
        find.textContaining('%s = non-empty text', findRichText: true),
        findsOneWidget,
      );
      expect(
        find.textContaining(
          '%d = a non-negative whole number',
          findRichText: true,
        ),
        findsOneWidget,
      );
      await tester.tap(find.byKey(const Key('save-similar-format')));
      await tester.pumpAndSettle();
      expect(controller.value.similarityFormatFor('puzzles'), '%s\n%time');
      expect(find.text('3 matching entries in Puzzles'), findsOneWidget);
      expect(find.text('This is me').first, findsOneWidget);
    },
  );
  testWidgets(
    'settings flag persists and hides progress while retaining similar entries',
    (tester) async {
      final source = entry('source', '$puzzle\n500 Teile\n0:46:20');
      final controller = await _controller(<JournalEntry>[
        source,
        entry('untimed', puzzle, day: 2),
      ]);
      addTearDown(controller.dispose);
      expect(controller.value.similarProgressEnabled, isTrue);
      await tester.pumpWidget(_app(controller, const SettingsScreen()));
      expect(find.byKey(const Key('similar-progress-toggle')), findsNothing);
      expect(find.byKey(const Key('show-entry-time-toggle')), findsNothing);
      await tester.tap(find.byKey(const Key('open-feature-flags')));
      await tester.pumpAndSettle();
      await tester.scrollUntilVisible(
        find.byKey(const Key('similar-progress-toggle')),
        150,
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('similar-progress-toggle')));
      await tester.pumpAndSettle();
      expect(controller.value.similarProgressEnabled, isFalse);
      controller.setNoteSuggestionsEnabled(false);
      await tester.pump();
      final reopened = JournalController(store: testStore!);
      addTearDown(reopened.dispose);
      await reopened.initialize();
      expect(reopened.value.similarProgressEnabled, isFalse);
      expect(reopened.value.noteSuggestionsEnabled, isFalse);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pumpWidget(
        _app(reopened, SimilarEntriesScreen(sourceId: source.id)),
      );
      await tester.pumpAndSettle();
      expect(find.text('2 matching entries in Puzzles'), findsOneWidget);
      expect(find.byType(ProgressChart), findsNothing);
      expect(find.byKey(const Key('shot-timeline')), findsNothing);
      reopened.setSimilarProgressEnabled(true);
      await tester.pumpAndSettle();
      expect(find.byType(ProgressChart), findsOneWidget);
      expect(find.byKey(const Key('progress-chart')), findsOneWidget);
      expect(reopened.value.noteSuggestionsEnabled, isFalse);
      reopened.setSimilarProgressEnabled(false);
      await tester.pumpAndSettle();
      // Untimed entries use the same flag for the Zeitstrahl.
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pumpWidget(
        _app(reopened, const SimilarEntriesScreen(sourceId: 'untimed')),
      );
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('shot-timeline')), findsNothing);
      reopened.setSimilarProgressEnabled(true);
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('shot-timeline')), findsOneWidget);
    },
  );
  test('duration axis zooms to measurements using clean time intervals', () {
    final range = progressAxisRange(<double>[
      3193.55,
      2780,
      3000,
    ], ProgressMetric.duration);
    expect(range, (minimum: 2760.0, maximum: 3240.0, step: 120.0));
    final minute = progressAxisRange(<double>[
      600,
      660,
    ], ProgressMetric.duration);
    expect(minute, (minimum: 600.0, maximum: 660.0, step: 15.0));
    expect(
      List.generate(
        5,
        (i) => formatProgressValue(
          minute.minimum + minute.step * i,
          ProgressMetric.duration,
        ),
      ),
      <String>['0:10:00', '0:10:15', '0:10:30', '0:10:45', '0:11:00'],
    );
    final single = progressAxisRange(<double>[
      2780,
      2780,
    ], ProgressMetric.duration);
    expect(single, (minimum: 2779.0, maximum: 2781.0, step: 0.5));
    final zero = progressAxisRange(<double>[0], ProgressMetric.duration);
    expect(zero, (minimum: 0.0, maximum: 1.0, step: 0.5));
    expect(formatProgressValue(59.9999, ProgressMetric.duration), '0:01:00');
  });
  test('date ticks align a single timestamp with the centered point', () {
    final timestamp = DateTime(2026, 10, 4, 21, 19);
    expect(progressDateTicks([timestamp]), [
      (fraction: .5, label: '2026-10-04\n21:19:00'),
    ]);
    expect(progressDateTicks([timestamp, timestamp]), [
      (fraction: .5, label: '2026-10-04\n21:19:00'),
    ]);
    expect(
      progressDateTicks([
        timestamp,
        timestamp.add(const Duration(seconds: 30)),
      ]),
      [
        (fraction: 0.0, label: '21:19:00\n2026-10-04'),
        (fraction: 1.0, label: '21:19:30\n2026-10-04'),
      ],
    );
    expect(
      progressDateTicks([timestamp, timestamp.add(const Duration(days: 1))]),
      [
        (fraction: 0.0, label: '2026-10-04'),
        (fraction: 1.0, label: '2026-10-05'),
      ],
    );
  });

  test('shot intervals handle days, seconds, and simultaneous entries', () {
    expect(
      formatShotInterval(
        const Duration(days: 2, hours: 3, minutes: 4, seconds: 5),
      ),
      '2 days, 3 hours, 4 minutes, 5 seconds later',
    );
    expect(formatShotInterval(const Duration(seconds: 1)), '1 second later');
    expect(formatShotInterval(Duration.zero), 'At the same time');
    expect(
      formatShotInterval(const Duration(milliseconds: 250)),
      'Less than a second later',
    );
  });
  testWidgets(
    'offers only measured time and Zeitstrahl with dates and gaps for every shot',
    (tester) async {
      final source = entry('source', '$puzzle\n500 Teile\n0:46:20', day: 3);
      Widget chart(JournalEntry source) => MaterialApp(
        home: Scaffold(
          body: ProgressChart(
            matches: findSimilarEntries(source, <JournalEntry>[
              source,
              entry('earlier', '$puzzle\n1000 Teile\n0:53:13.55'),
              entry('untimed', puzzle, day: 2),
            ]),
            initialMetric: ProgressMetric.duration,
          ),
        ),
      );
      await tester.pumpWidget(chart(source));
      final dropdown = tester.widget<DropdownButton<String>>(
        find.byKey(const Key('progress-metric')),
      );
      expect(dropdown.items!.map((item) => item.value), <String>[
        '%time',
        '@timeline',
      ]);
      await tester.tap(find.byKey(const Key('progress-metric')));
      await tester.pumpAndSettle();
      expect(find.text('Pieces'), findsNothing);
      expect(find.text('Entries logged'), findsNothing);
      await tester.tap(find.text('Zeitstrahl').last);
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('shot-timeline')), findsOneWidget);
      expect(find.text('2026-10-01 00:00:00'), findsOneWidget);
      expect(find.text('2026-10-02 00:00:00'), findsOneWidget);
      expect(find.text('2026-10-03 00:00:00'), findsOneWidget);
      expect(find.text('1 day later'), findsNWidgets(2));
      expect(find.byKey(const Key('progress-chart')), findsNothing);
      await tester.tap(find.byKey(const Key('progress-metric')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Measured time').last);
      await tester.pumpAndSettle();
      expect(find.text('Measured time'), findsOneWidget);
      expect(find.byKey(const Key('progress-chart')), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );
  test('detects puzzle title, pieces and measured duration', () {
    for (final format in <String>['', template]) {
      final measurement = EntryMeasurement.parse(
        '$puzzle\n500 Teile\n0:46:20',
        format: format,
      )!;
      expect(measurement.text, puzzle);
      expect(measurement.pieces, 500);
      expect(measurement.seconds, 2780);
    }
    final plain = EntryMeasurement.parse('Running 00:25:30 5')!;
    expect(plain.text, 'Running');
    expect(plain.pieces, 5);
    expect(plain.seconds, 1530);
    final tagged = EntryMeasurement.parse(
      '<text:Running> <time:00:25:30> <pieces:5>',
    )!;
    expect(tagged.text, plain.text);
    expect(tagged.seconds, plain.seconds);
    expect(tagged.pieces, plain.pieces);
    final fractional = EntryMeasurement.parse(
      '$puzzle\n500 Teile\n0:53:13.55',
    )!;
    expect(fractional.text, puzzle);
    expect(fractional.seconds, 3193.55);
    expect(
      EntryMeasurement.parse(
        '$puzzle\n500 Teile\n0:53:13.55',
        format: template,
      )!.seconds,
      3193.55,
    );
  });

  test(
    'auto-detects short and day-prefixed elapsed times and normalizes overflow',
    () {
      for (final (duration, expected) in <(String, double)>[
        ('11:12', 672),
        ('00:11:12', 672),
        ('1d 11:12:90', 126810),
        ('1d 11:12:90.123', 126810.123),
        ('1d 11:12:90,123', 126810.123),
        ('1D 11:12:90', 126810),
        ('1d 11:12', 87072),
        ('11:90', 750),
        ('00:99:20', 5960),
        ('11:12.55', 672.55),
        ('11:12,55', 672.55),
      ]) {
        final measurement = EntryMeasurement.parse('This is me\n$duration')!;
        expect(measurement.text, 'This is me');
        expect(measurement.seconds, expected);
        final custom = EntryMeasurement.parse(
          'This is me\n$duration',
          format: '%s\n%time',
        )!;
        expect(custom.seconds, expected);
        expect(custom.text, 'This is me');
      }
      final source = entry('source', 'This is me\n11:12');
      final matches = findSimilarEntries(source, <JournalEntry>[
        source,
        entry('long', 'This is me\n00:11:12'),
        entry('days', 'This is me\n1d 11:12:90'),
      ]);
      expect(matches, hasLength(3));
      expect(
        EntryMeasurement.parse('This is me\n11:12:90:00')!.seconds,
        isNull,
      );
      expect(EntryMeasurement.parse('This is me\n-11:12')!.seconds, isNull);
      expect(EntryMeasurement.parse('11:12'), isNull);
    },
  );

  test('keeps milliseconds when displaying duration measurements', () {
    expect(
      formatProgressValue(126810.123, ProgressMetric.duration),
      '35:13:30.123',
    );
    expect(formatProgressValue(59.999, ProgressMetric.duration), '0:00:59.999');
    expect(formatProgressValue(0.001, ProgressMetric.duration), '0:00:00.001');
    expect(formatProgressValue(3193.55, ProgressMetric.duration), '0:53:13.55');
    expect(
      EntryMeasurement.detectFormat('Running\n1d 11:12:90.123'),
      '%s\n%time',
    );
  });

  test('floating-point fields accept signs, decimals and exponents', () {
    for (final (input, expected) in <(String, double)>[
      ('12.345', 12.345),
      ('-0.5', -0.5),
      ('+12,345', 12.345),
      ('.125', .125),
      ('42', 42),
      ('1.25e-3', .00125),
    ]) {
      final parsed = EntryMeasurement.parse(
        'Running | $input',
        format: '%s | %f',
      )!;
      expect(parsed.text, 'Running');
      expect(parsed.number, expected);
    }
    for (final invalid in ['NaN', 'Infinity', '1e999', '1.2.3', '1e', '--1']) {
      expect(
        EntryMeasurement.parse('Running | $invalid', format: '%s | %f'),
        isNull,
      );
    }
    expect(EntryMeasurement.validFormat('%s %f %f'), isFalse);
  });

  test(
    'signed integer fields accept signs but reject decimals and overflow',
    () {
      for (final (input, expected) in <(String, int)>[
        ('-5', -5),
        ('+5', 5),
        ('0', 0),
        ('42', 42),
        ('-0005', -5),
      ]) {
        final parsed = EntryMeasurement.parse(
          'Running | $input',
          format: '%s | %i',
        )!;
        expect(parsed.text, 'Running');
        expect(parsed.integer, expected);
        expect(parsed.pieces, isNull);
      }
      for (final invalid in [
        '1.5',
        '--5',
        '- 5',
        '+',
        '1e3',
        '999999999999999999999999999',
      ]) {
        expect(
          EntryMeasurement.parse('Running | $invalid', format: '%s | %i'),
          isNull,
        );
      }
      expect(EntryMeasurement.parse('Running | -5', format: '%s | %d'), isNull);
      expect(EntryMeasurement.validFormat('%s %i %i'), isFalse);
    },
  );

  test(
    'boolean fields accept true/false, yes/no and 1/0 without case sensitivity',
    () {
      for (final (input, expected) in <(String, bool)>[
        ('true', true),
        ('FALSE', false),
        ('Yes', true),
        ('no', false),
        ('1', true),
        ('0', false),
      ]) {
        final parsed = EntryMeasurement.parse(
          'Running | $input',
          format: '%s | %bool',
        )!;
        expect(parsed.boolean, expected);
        expect(parsed.text, 'Running');
      }
      for (final invalid in ['maybe', '2', '-1', 'trueish', 'yes no', '']) {
        expect(
          EntryMeasurement.parse('Running | $invalid', format: '%s | %bool'),
          isNull,
        );
      }
      expect(EntryMeasurement.validFormat('%s %bool %bool'), isFalse);
    },
  );

  test(
    'skip consumes ignored fields, including multiline and empty values',
    () {
      const format = '%s | %skip | %i | %bool | %time';
      final source = entry(
        'source',
        'Running | Note\nwith 99 and 12:34 | -5 | yes | 11:12.123',
      );
      final parsed = EntryMeasurement.parse(source.body, format: format)!;
      expect(parsed.text, 'Running');
      expect(parsed.integer, -5);
      expect(parsed.boolean, isTrue);
      expect(parsed.seconds, 672.123);
      final matches = findSimilarEntries(source, [
        source,
        entry('match', 'Running | Different note | +3 | false | 00:10'),
        entry('empty', 'Running |  | 0 | 1 | 00:20'),
        entry('different', 'Cycling | Same note | -5 | yes | 11:12'),
        entry('invalid', 'Running | Note | -5 | maybe | 11:12'),
      ], format: format);
      expect(matches.map((match) => match.entry.id), [
        'empty',
        'match',
        'source',
      ]);
      expect(
        EntryMeasurement.parse(
          'ignored\nline | Running',
          format: '%skip | %s',
        )!.text,
        'Running',
      );
      expect(
        EntryMeasurement.parse('Running | ', format: '%s | %skip')!.text,
        'Running',
      );
      expect(EntryMeasurement.validFormat('%skip %i %bool'), isTrue);
      expect(EntryMeasurement.validFormat('%s %skip %skip'), isFalse);
    },
  );

  test('repeated named fields retain each typed measurement and label', () {
    final parsed = EntryMeasurement.parse(
      'Running | 72.5 | 5,2 | 6 | 10 | -1 | +2 | yes | false | 11:12.123 | 00:10 | notes | extra',
      format:
          '%s(activity) | %f(weight) | %f(distance) | %d(reps) | %d(sets) | '
          '%i(change) | %i(offset) | %bool(done) | %bool(outside) | '
          '%time(first) | %time(second) | %skip(note) | %skip(extra)',
    )!;
    expect(parsed.text, 'Running');
    expect(parsed.fields.map((key, field) => MapEntry(key, field.value)), {
      'activity': 'Running',
      'weight': 72.5,
      'distance': 5.2,
      'reps': 6,
      'sets': 10,
      'change': -1,
      'offset': 2,
      'done': true,
      'outside': false,
      'first': 672.123,
      'second': 10.0,
    });
    expect(parsed.fields['weight']!.type, '%f');
    expect(parsed.fields['first']!.type, '%time');
    expect(parsed.number, 72.5);
    expect(parsed.seconds, 672.123);
    expect(() => parsed.fields.clear(), throwsUnsupportedError);
  });

  test('unnamed measurements take precedence regardless of field order', () {
    for (final (body, format) in <(String, String)>[
      (
        'Running | 72.5 | 5.2 | 11:12 | 00:10',
        '%s | %f(weight) | %f | %time(lap) | %time',
      ),
      (
        'Running | 5.2 | 72.5 | 00:10 | 11:12',
        '%s | %f | %f(weight) | %time | %time(lap)',
      ),
    ]) {
      final parsed = EntryMeasurement.parse(body, format: format)!;
      expect(parsed.number, 5.2);
      expect(parsed.seconds, 10);
      expect(parsed.fields['weight']!.value, 72.5);
      expect(parsed.fields['lap']!.value, 672.0);
    }
  });

  test('named dates group components independently and validate every date', () {
    const format =
        '%s | %dd(birth).%mm(birth).%yyyy(birth) | %mm(visit):%dd(visit):%yy(visit)';
    final parsed = EntryMeasurement.parse(
      'Running | 01.10.1993 | 02:29:24',
      format: format,
    )!;
    expect(parsed.fields['birth']!.value, DateTime(1993, 10, 1));
    expect(parsed.fields['visit']!.value, DateTime(2024, 2, 29));
    expect(formatNamedMeasurement(parsed.fields['birth']!), '1993-10-01');
    expect(
      EntryMeasurement.parse('Running | 01.10.1993 | 02:29:23', format: format),
      isNull,
    );
  });

  test(
    'field names must be valid and unique while search text is unambiguous',
    () {
      for (final valid in [
        '%s %f(weight) %f(distance)',
        '%s(title) %i(rep_count) %i(rep-count)',
        '%s %bool(done) %bool(Done)',
        '%s %skip(_note) %skip(note2)',
      ]) {
        expect(EntryMeasurement.validFormat(valid), isTrue, reason: valid);
      }
      for (final invalid in [
        '%s %f(weight) %f(weight)',
        '%s %f(weight) %i(weight)',
        '%s %f()',
        '%s %f(2weight)',
        '%s %f(weight kg)',
        '%s %f(weight',
        '%s %f(weight!)',
        '%s(title) %s(note)',
        '%s %dd(birth) %mm(visit) %yyyy(birth)',
        '%s %dd(date) %mm(date) %yyyy(date) %yy(date)',
        '%s %dd(date) %mm(date) %yyyy(date) %f(date)',
      ]) {
        expect(EntryMeasurement.validFormat(invalid), isFalse, reason: invalid);
      }
    },
  );

  testWidgets(
    'named measurements appear with labels and persist in the template',
    (tester) async {
      const format = '%s\n%f(weight) kg\n%f(distance) km';
      final source = entry('source', 'Running\n72.5 kg\n5.2 km');
      final controller = await _controller([
        source,
        entry('match', 'Running\n73.1 kg\n10 km'),
        entry('different', 'Cycling\n72.5 kg\n5.2 km'),
      ]);
      addTearDown(controller.dispose);
      await controller.setSimilarityFormat('puzzles', format);
      await tester.pumpWidget(
        _app(controller, SimilarEntriesScreen(sourceId: source.id)),
      );
      await tester.pumpAndSettle();
      expect(find.text('2 matching entries in Puzzles'), findsOneWidget);
      expect(
        find.textContaining('weight: 72.5\ndistance: 5.2'),
        findsOneWidget,
      );
      expect(
        find.textContaining('weight: 73.1\ndistance: 10.0'),
        findsOneWidget,
      );
      await tester.tap(find.byKey(const Key('configure-similar-format')));
      await tester.pumpAndSettle();
      expect(
        tester
            .widget<TextFormField>(
              find.byKey(const Key('similar-format-field')),
            )
            .controller!
            .text,
        format,
      );
      await tester.tap(find.byKey(const Key('save-similar-format')));
      await tester.pumpAndSettle();
      final restarted = JournalController(store: testStore!);
      addTearDown(restarted.dispose);
      await restarted.initialize();
      expect(restarted.value.similarityFormatFor('puzzles'), format);
    },
  );

  test(
    'measurement-only templates match all valid entries in the same diary',
    () {
      const format = '%f(weight) kg';
      final source = entry('source', '72.5 kg');
      final parsed = EntryMeasurement.parse(source.body, format: format)!;
      expect(parsed.text, isEmpty);
      expect(parsed.plotFields['weight']!.value, 72.5);
      final matches = findSimilarEntries(source, [
        source,
        entry('earlier', '73.125 kg', day: 2),
        entry('comma', '71,8 kg', day: 3),
        entry('invalid', 'A note'),
        entry('other-diary', '72.5 kg', diary: 'other'),
        entry('deleted', '74.1 kg').copyWith(deletedAt: DateTime(2026, 10, 4)),
      ], format: format);
      expect(matches.map((match) => match.entry.id), [
        'source',
        'earlier',
        'comma',
      ]);
      expect(EntryMeasurement.validFormat('%f'), isTrue);
      expect(EntryMeasurement.parse('72.5', format: '%f')!.number, 72.5);
      expect(EntryMeasurement.validFormat('%skip'), isFalse);
      expect(EntryMeasurement.validFormat('kg'), isFalse);
      expect(EntryMeasurement.parse(' | 72.5', format: '%s | %f'), isNull);
    },
  );

  test(
    'numeric chart values preserve decimals and ranges support negatives',
    () {
      expect(formatProgressValue(72.125, ProgressMetric.number), '72.125');
      expect(formatProgressValue(-5.2, ProgressMetric.number), '-5.2');
      expect(
        formatProgressValue(100000000000, ProgressMetric.number),
        '100000000000',
      );
      expect(
        formatProgressValue(72.60000000000001, ProgressMetric.number),
        '72.6',
      );
      final range = progressAxisRange([-5.2, -5.2], ProgressMetric.number);
      expect(range.minimum, lessThan(-5.2));
      expect(range.maximum, greaterThan(-5.2));
      expect(range.step, greaterThan(0));
      final tiny = progressAxisRange([0.00001, 0.00002], ProgressMetric.number);
      expect(tiny.step, lessThan(0.00001));
      expect(tiny.minimum, lessThanOrEqualTo(0.00001));
      expect(tiny.maximum, greaterThanOrEqualTo(0.00002));
    },
  );

  testWidgets('measurement-only weight diary shows a numeric curve', (
    tester,
  ) async {
    final source = entry('source', '72.5 kg');
    final controller = await _controller([
      source,
      entry('later', '72.125 kg', day: 2),
    ]);
    addTearDown(controller.dispose);
    await controller.setSimilarityFormat('puzzles', '%f(weight) kg');
    await tester.pumpWidget(
      _app(controller, SimilarEntriesScreen(sourceId: source.id)),
    );
    await tester.pumpAndSettle();
    expect(find.text('Measurements'), findsOneWidget);
    expect(find.text('2 matching entries in Puzzles'), findsOneWidget);
    await tester.ensureVisible(find.byKey(const Key('progress-metric')));
    await tester.pumpAndSettle();
    expect(find.text('weight'), findsOneWidget);
    expect(find.byKey(const Key('progress-chart')), findsOneWidget);
    expect(find.textContaining(' · 72.125'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets(
    'chart switches between named floats, integers, times and timeline',
    (tester) async {
      const format = '%f(weight) | %f(distance) | %i(change) | %time(lap)';
      final source = entry('source', '72.5 | 5.2345 | -2 | 11:12.123', day: 2);
      final matches = findSimilarEntries(source, [
        source,
        entry('earlier', '73.125 | 4.1 | -2 | 00:10'),
      ], format: format);
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: ProgressChart(
              matches: matches,
              initialMetric: ProgressMetric.number,
            ),
          ),
        ),
      );
      expect(find.textContaining(' · 72.5'), findsOneWidget);
      final dropdown = tester.widget<DropdownButton<String>>(
        find.byKey(const Key('progress-metric')),
      );
      expect(dropdown.items!.map((item) => item.value), [
        'weight',
        'distance',
        'change',
        'lap',
        '@timeline',
      ]);
      for (final (label, value) in [
        ('distance', '5.2345'),
        ('change', '-2'),
        ('lap', '0:11:12.123'),
      ]) {
        await tester.tap(find.byKey(const Key('progress-metric')));
        await tester.pumpAndSettle();
        await tester.tap(find.text(label).last);
        await tester.pumpAndSettle();
        expect(find.textContaining(' · $value'), findsOneWidget);
        expect(find.byKey(const Key('progress-chart')), findsOneWidget);
      }
      await tester.tap(find.byKey(const Key('progress-metric')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Zeitstrahl').last);
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('shot-timeline')), findsOneWidget);
      await tester.tap(find.byKey(const Key('progress-metric')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('weight').last);
      await tester.pumpAndSettle();
      expect(find.textContaining(' · 72.5'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );

  test('date fields respect order, separators and year width', () {
    for (final (input, format, expected) in <(String, String, DateTime)>[
      ('01.10.1993', '%dd.%mm.%yyyy', DateTime(1993, 10, 1)),
      ('01:10:1993', '%dd:%mm:%yyyy', DateTime(1993, 10, 1)),
      ('01:10:93', '%dd:%mm:%yy', DateTime(1993, 10, 1)),
      ('10:01:1993', '%mm:%dd:%yyyy', DateTime(1993, 10, 1)),
      ('2024-02-29', '%yyyy-%mm-%dd', DateTime(2024, 2, 29)),
      ('01:01:00', '%dd:%mm:%yy', DateTime(2000)),
      ('01:01:69', '%dd:%mm:%yy', DateTime(2069)),
      ('01:01:70', '%dd:%mm:%yy', DateTime(1970)),
    ]) {
      final parsed = EntryMeasurement.parse(
        'Running | $input',
        format: '%s | $format',
      )!;
      expect(parsed.text, 'Running');
      expect(parsed.date, expected);
      expect(parsed.pieces, isNull);
    }
    for (final input in [
      '29.02.2023',
      '31.04.2024',
      '00.10.1993',
      '01.13.1993',
      '01.00.1993',
      '01.10.0000',
      '1.10.1993',
      '01.10.93',
      '01:10:1993',
    ]) {
      expect(
        EntryMeasurement.parse(
          'Running | $input',
          format: '%s | %dd.%mm.%yyyy',
        ),
        isNull,
      );
    }
    for (final format in [
      '%s %dd',
      '%s %dd %mm',
      '%s %yy',
      '%s %dd %dd %mm %yyyy',
      '%s %dd %mm %yyyy %yy',
      '%s %ff',
    ]) {
      expect(EntryMeasurement.validFormat(format), isFalse);
    }
  });

  test('all template fields coexist and only text determines similarity', () {
    const format = '%s | %d | %f | %mm:%dd:%yyyy | %time';
    final source = entry(
      'source',
      'Running | 5 | 1.25 | 10:01:1993 | 1d 11:12:90.123',
    );
    final parsed = EntryMeasurement.parse(source.body, format: format)!;
    expect(parsed.text, 'Running');
    expect(parsed.pieces, 5);
    expect(parsed.number, 1.25);
    expect(parsed.date, DateTime(1993, 10, 1));
    expect(parsed.seconds, 126810.123);
    final matches = findSimilarEntries(source, [
      source,
      entry('match', 'Running | 10 | -0.5 | 02:29:2024 | 11:12.456'),
      entry('different', 'Cycling | 5 | 1.25 | 10:01:1993 | 11:12'),
      entry('invalid', 'Running | 5 | 1.25 | 02:29:2023 | 11:12'),
    ], format: format);
    expect(matches.map((match) => match.entry.id), ['match', 'source']);
  });

  test(
    'custom formats allow different order, separators and multiline text',
    () {
      final measurement = EntryMeasurement.parse(
        'Time = 2:01:02 | Count = 25 | Name = Puzzle\nwith two lines',
        format: 'Time = %time | Count = %d | Name = %s',
      )!;
      expect(measurement.text, 'Puzzle\nwith two lines');
      expect(measurement.seconds, 7262);
      expect(measurement.pieces, 25);
      expect(
        EntryMeasurement.parse('No measurement', format: template),
        isNull,
      );
      final legacy = EntryMeasurement.parse(
        'This is me\n11:12',
        format: '<text:%s>\n<time:00:00:00>',
      )!;
      expect(legacy.text, 'This is me');
      expect(legacy.seconds, 672);
      expect(EntryMeasurement.validFormat('%s %s'), isFalse);
      expect(EntryMeasurement.validFormat('%s <text:%s>'), isFalse);
      expect(EntryMeasurement.validFormat('%s %unknown'), isFalse);
      expect(EntryMeasurement.validFormat('%s %d'), isTrue);
      expect(EntryMeasurement.validFormat('%s %s'), isFalse);
      expect(EntryMeasurement.validFormat('%time'), isTrue);
      expect(
        EntryMeasurement.parse('Puzzle 0:99:20', format: '%s %time')!.seconds,
        5960,
      );
      expect(EntryMeasurement.parse('Route 66')!.text, 'Route 66');
      expect(EntryMeasurement.parse('500 Teile\n0:46:20'), isNull);
    },
  );

  test(
    'matches text only within the source diary and orders by creation date',
    () {
      final source = entry('source', '$puzzle\n500 Teile\n0:46:20', day: 3);
      final earlier = entry(
        'earlier',
        '${puzzle.toUpperCase()}\n1000 Teile\n0:50:10',
      );
      final substring = entry('extra', '$puzzle extra\n0:40:00', day: 2);
      final matches = findSimilarEntries(source, <JournalEntry>[
        source,
        earlier,
        substring,
        entry('other-diary', source.body, diary: 'other'),
        entry('different', 'Different puzzle\n500 Teile\n0:46:20'),
        entry('deleted', source.body).copyWith(deletedAt: DateTime(2026)),
      ]);
      expect(matches.map((m) => m.entry.id), <String>[
        'earlier',
        'extra',
        'source',
      ]);
      expect(matches.map((m) => m.measurement.seconds), <int>[
        3010,
        2400,
        2780,
      ]);
      final numeric = entry('number', '500');
      expect(
        findSimilarEntries(numeric, <JournalEntry>[source, numeric]).length,
        1,
      );
    },
  );

  testWidgets(
    'similar badge follows the diary format and supports duration-only entries',
    (tester) async {
      final source = entry('source', '11:12');
      final controller = await _controller([
        source,
        entry('other-time', '00:10'),
        entry('other-diary', '12:00', diary: 'other'),
        entry('deleted', '13:00').copyWith(deletedAt: DateTime(2026)),
        entry('invalid', 'A note'),
      ]);
      addTearDown(controller.dispose);
      await tester.pumpWidget(
        _app(controller, EntryEditorScreen(entryId: source.id)),
      );
      await tester.pumpAndSettle();
      expect(
        tester
            .widget<IconButton>(find.byKey(const Key('show-similar')))
            .onPressed,
        isNull,
      );
      await controller.setSimilarityFormat('puzzles', '%time');
      await tester.pumpAndSettle();
      expect(
        tester
            .widget<IconButton>(find.byKey(const Key('show-similar')))
            .onPressed,
        isNotNull,
      );
      final badge = tester.widget<Badge>(
        find.byKey(const Key('similar-count-badge')),
      );
      expect((badge.label! as Text).data, '1');
      await controller.setSimilarityFormat('puzzles', '%s');
      await tester.pumpAndSettle();
      expect(
        (tester
                    .widget<Badge>(find.byKey(const Key('similar-count-badge')))
                    .label!
                as Text)
            .data,
        '0',
      );
    },
  );

  testWidgets(
    'entry action opens similar results and duration graph at the end',
    (tester) async {
      final source = entry('source', '$puzzle\n500 Teile\n0:46:20', day: 3);
      final controller = await _controller(<JournalEntry>[
        source,
        entry('earlier', '$puzzle\n1000 Teile\n0:50:10'),
        entry('missing', puzzle, day: 2),
        entry('other', source.body, diary: 'other'),
      ]);
      addTearDown(controller.dispose);
      await tester.pumpWidget(
        _app(controller, EntryEditorScreen(entryId: source.id)),
      );
      await tester.pumpAndSettle();
      final badge = tester.widget<Badge>(
        find.byKey(const Key('similar-count-badge')),
      );
      expect((badge.label! as Text).data, '2');
      await tester.tap(find.byKey(const Key('show-similar')));
      await tester.pumpAndSettle();
      expect(find.text('3 matching entries in Puzzles'), findsOneWidget);
      expect(find.byKey(const Key('similar-entry-other')), findsNothing);
      expect(find.text('Measured time'), findsOneWidget);
      await tester.scrollUntilVisible(
        find.byKey(const Key('progress-chart')),
        150,
        scrollable: find.byType(Scrollable).last,
      );
      await tester.pumpAndSettle();
      expect(find.text('Creation date'), findsOneWidget);
      expect(
        find.text(
          '1 entry without this measurement is omitted from the chart.',
        ),
        findsOneWidget,
      );
      expect(find.textContaining('0:46:20', findRichText: true), findsWidgets);
      await tester.tap(find.byKey(const Key('progress-chart')));
      await tester.pump();
      expect(find.byKey(const Key('progress-selected-value')), findsOneWidget);
    },
  );

  testWidgets(
    'no time defaults to Zeitstrahl and format preference survives restart',
    (tester) async {
      final source = entry('source', puzzle, day: 2);
      final controller = await _controller(<JournalEntry>[
        source,
        entry('earlier', puzzle),
      ]);
      addTearDown(controller.dispose);
      await tester.pumpWidget(
        _app(controller, SimilarEntriesScreen(sourceId: source.id)),
      );
      await tester.pumpAndSettle();
      expect(find.text('Zeitstrahl'), findsOneWidget);
      expect(find.text('Progress over time'), findsNothing);
      expect(find.byKey(const Key('progress-metric')), findsNothing);
      expect(find.byKey(const Key('shot-timeline')), findsOneWidget);
      expect(find.text('1 day later'), findsOneWidget);
      await tester.tap(find.byKey(const Key('configure-similar-format')));
      await tester.pumpAndSettle();
      await tester.enterText(
        find.byKey(const Key('similar-format-field')),
        template,
      );
      await tester.tap(find.byKey(const Key('save-similar-format')));
      await tester.pumpAndSettle();
      expect(controller.value.similarityFormatFor('puzzles'), template);
      expect(find.text('No searchable text detected'), findsOneWidget);
      expect(find.byKey(const Key('progress-chart')), findsNothing);
      // Existing preference updates must retain the saved format.
      controller.setShowEntryTime(true);
      await tester.pump();
      final restarted = JournalController(store: testStore!);
      addTearDown(restarted.dispose);
      await restarted.initialize();
      expect(restarted.value.similarityFormatFor('puzzles'), template);
      expect(restarted.value.showEntryTime, isTrue);
    },
  );
}

MemoryJournalStore? testStore;
Future<JournalController> _controller(List<JournalEntry> entries) async {
  testStore = MemoryJournalStore(
    JournalSnapshot(
      diaries: <Diary>[
        Diary(
          id: 'puzzles',
          name: 'Puzzles',
          colorValue: 0xFF806BFF,
          createdAt: DateTime(2026),
        ),
        Diary(
          id: 'other',
          name: 'Other',
          colorValue: 0xFF806BFF,
          createdAt: DateTime(2026),
        ),
      ],
      entries: entries,
    ),
  );
  final controller = JournalController(store: testStore!);
  await controller.initialize();
  controller.selectDiary('other');
  return controller;
}

Widget _app(JournalController controller, Widget home) =>
    ChangeNotifierProvider<JournalController>.value(
      value: controller,
      child: MaterialApp(home: home),
    );
