import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/app/settings_screen.dart';
import 'package:photo_journal/domain/journal_entry.dart';
import 'package:photo_journal/features/entry/entry_editor_screen.dart';
import 'package:photo_journal/features/entry/note_word_completion.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:provider/provider.dart';

JournalEntry note(String id, String text, {int day = 1}) => JournalEntry(
  id: id,
  diaryId: 'everyday',
  body: text,
  createdAt: DateTime(2026, 10, day),
  occurredAt: DateTime(2026, 10, day),
  updatedAt: DateTime(2026, 10, day),
);

void main() {
  testWidgets(
    'settings flag persists and hides suggestions without disabling editing',
    (tester) async {
      final store = MemoryJournalStore();
      final controller = JournalController(store: store);
      addTearDown(controller.dispose);
      final previous = await controller.createDraft();
      controller.updateEntry(previous.id, body: 'Ravensburger Puzzle');
      await controller.flush();
      expect(controller.value.noteSuggestionsEnabled, isTrue);
      await tester.pumpWidget(
        ChangeNotifierProvider<JournalController>.value(
          value: controller,
          child: MaterialApp(key: UniqueKey(), home: const SettingsScreen()),
        ),
      );
      expect(find.byKey(const Key('note-suggestions-toggle')), findsNothing);
      await tester.tap(find.byKey(const Key('open-feature-flags')));
      await tester.pumpAndSettle();
      await tester.ensureVisible(
        find.byKey(const Key('note-suggestions-toggle')),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('note-suggestions-toggle')));
      await tester.pumpAndSettle();
      expect(controller.value.noteSuggestionsEnabled, isFalse);
      controller.setShowEntryTime(true);
      await tester.pump();
      final reopened = JournalController(store: store);
      addTearDown(reopened.dispose);
      await reopened.initialize();
      expect(reopened.value.noteSuggestionsEnabled, isFalse);
      expect(reopened.value.showEntryTime, isTrue);
      await tester.pumpWidget(
        ChangeNotifierProvider<JournalController>.value(
          value: reopened,
          child: MaterialApp(key: UniqueKey(), home: const EntryEditorScreen()),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('note-word-suggestions')), findsNothing);
      await tester.enterText(find.byKey(const Key('entryBodyField')), 'Rav');
      await tester.pump();
      expect(reopened.value.entries.last.body, 'Rav');
      expect(find.byKey(const Key('note-word-suggestions')), findsNothing);
      reopened.setNoteSuggestionsEnabled(true);
      await tester.pump();
      expect(
        find.byKey(const Key('note-suggestion-Ravensburger')),
        findsOneWidget,
      );
      await reopened.flush();
      final enabledAgain = JournalController(store: store);
      addTearDown(enabledAgain.dispose);
      await enabledAgain.initialize();
      expect(enabledAgain.value.noteSuggestionsEnabled, isTrue);
    },
  );
  test('suggests frequent opening words without any text', () {
    final model = NoteWordCompletion([
      note('1', 'Ravensburger Puzzle Cute'),
      note('2', 'Ravensburger Puzzle Chaos'),
      note('3', 'Evening walk', day: 2),
    ]);
    final suggestions = model.suggest('', 0);
    expect(suggestions.first.word, 'Ravensburger');
    expect(suggestions.first.start, 0);
    expect(suggestions.first.end, 0);
    expect(suggestions.map((s) => s.word).toSet().length, suggestions.length);
  });

  test(
    'predicts contextual next words and the first word of an empty line',
    () {
      final model = NoteWordCompletion([
        note('1', 'Ravensburger Puzzle Cute\n500 Teile\n0:46:20'),
        note('2', 'Ravensburger Puzzle Cute\n500 Teile\n0:53:13.55'),
        note('3', 'Ravensburger Puzzle Chaos\n1000 Teile'),
      ]);
      for (final (text, expected) in <(String, String)>[
        ('Ravensburger ', 'Puzzle'),
        ('Ravensburger Puzzle ', 'Cute'),
        ('Ravensburger Puzzle Cute\n', '500'),
        ('Ravensburger Puzzle Cute\n500 ', 'Teile'),
        ('\n', 'Ravensburger'),
      ]) {
        expect(model.suggest(text, text.length).first.word, expected);
      }
    },
  );

  test(
    'completes prefixes at the caret including German words and preserves replacement bounds',
    () {
      final model = NoteWordCompletion([note('1', 'Schöne Grüße aus Köln')]);
      expect(model.suggest('schö', 4).first.word, 'Schöne');
      const text = 'Schöne Grxx aus Berlin';
      final completion = model.suggest(text, 9).first;
      expect(completion.word, 'Grüße');
      expect(completion.start, 7);
      expect(completion.end, 11);
      expect(model.suggest('nevermatchingprefix', 19), isEmpty);
      expect(model.suggest('', -1), isEmpty);
      expect(NoteWordCompletion([]).suggest('', 0), isEmpty);
    },
  );

  testWidgets(
    'new notes suggest on blank lines and accepted chips update the saved note',
    (tester) async {
      final controller = JournalController(store: MemoryJournalStore());
      addTearDown(controller.dispose);
      final previous = await controller.createDraft();
      controller.updateEntry(
        previous.id,
        body: 'Ravensburger Puzzle Cute\n500 Teile\n0:46:20',
      );
      await controller.flush();
      final otherDiary = controller.createDiary('Other');
      final other = await controller.createDraft(diaryId: otherDiary.id);
      controller.updateEntry(other.id, body: 'Unrelated Other');
      final deleted = await controller.createDraft();
      controller.updateEntry(deleted.id, body: 'Deleted Secret');
      controller.deleteEntry(deleted.id);
      await controller.flush();
      await tester.pumpWidget(
        ChangeNotifierProvider<JournalController>.value(
          value: controller,
          child: const MaterialApp(home: EntryEditorScreen()),
        ),
      );
      await tester.pumpAndSettle();
      expect(
        find.byKey(const Key('note-suggestion-Ravensburger')),
        findsOneWidget,
      );
      expect(find.byKey(const Key('note-suggestion-Unrelated')), findsNothing);
      expect(find.byKey(const Key('note-suggestion-Deleted')), findsNothing);
      await tester.ensureVisible(
        find.byKey(const Key('note-suggestion-Ravensburger')),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('note-suggestion-Ravensburger')));
      await tester.pump();
      final field = tester.widget<TextField>(
        find.byKey(const Key('entryBodyField')),
      );
      expect(field.controller!.text, 'Ravensburger ');
      final draft = controller.value.entries.last;
      expect(draft.body, field.controller!.text);
      expect(find.byKey(const Key('note-suggestion-Puzzle')), findsOneWidget);
      await tester.enterText(
        find.byKey(const Key('entryBodyField')),
        'Ravensburger Puzzle Cute\n',
      );
      await tester.pump();
      expect(find.byKey(const Key('note-suggestion-500')), findsOneWidget);
      await tester.ensureVisible(find.byKey(const Key('note-suggestion-500')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('note-suggestion-500')));
      await tester.pump();
      expect(field.controller!.text, 'Ravensburger Puzzle Cute\n500 ');
      expect(
        controller.value.entryById(draft.id)!.body,
        field.controller!.text,
      );
      await controller.flush();
      await tester.tap(find.byKey(const Key('entryDiaryPicker')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Other').last);
      await tester.pump();
      await tester.enterText(find.byKey(const Key('entryBodyField')), '');
      await tester.pump();
      expect(
        find.byKey(const Key('note-suggestion-Unrelated')),
        findsOneWidget,
      );
      expect(
        find.byKey(const Key('note-suggestion-Ravensburger')),
        findsNothing,
      );
    },
  );

  testWidgets('selection hides suggestions and cursor changes recompute them', (
    tester,
  ) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    final previous = await controller.createDraft();
    controller.updateEntry(previous.id, body: 'Schöne Grüße aus Köln');
    await controller.flush();
    await tester.pumpWidget(
      ChangeNotifierProvider<JournalController>.value(
        value: controller,
        child: const MaterialApp(home: EntryEditorScreen()),
      ),
    );
    await tester.pumpAndSettle();
    await tester.enterText(
      find.byKey(const Key('entryBodyField')),
      'Schöne Grxx aus Berlin',
    );
    final field = tester.widget<TextField>(
      find.byKey(const Key('entryBodyField')),
    );
    field.controller!.selection = const TextSelection.collapsed(offset: 9);
    await tester.pump();
    expect(find.byKey(const Key('note-suggestion-Grüße')), findsOneWidget);
    await tester.ensureVisible(find.byKey(const Key('note-suggestion-Grüße')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('note-suggestion-Grüße')));
    await tester.pump();
    expect(field.controller!.text, 'Schöne Grüße aus Berlin');
    expect(field.controller!.selection.extentOffset, 13);
    field.controller!.selection = const TextSelection(
      baseOffset: 0,
      extentOffset: 6,
    );
    await tester.pump();
    expect(find.byKey(const Key('note-word-suggestions')), findsNothing);
  });
}
