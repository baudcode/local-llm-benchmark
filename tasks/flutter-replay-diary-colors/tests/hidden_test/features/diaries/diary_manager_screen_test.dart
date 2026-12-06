import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/features/diaries/diary_manager_screen.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:provider/provider.dart';

void main() {
  testWidgets('custom color validates input and survives reload', (
    tester,
  ) async {
    final store = MemoryJournalStore();
    final controller = JournalController(store: store);
    addTearDown(controller.dispose);
    final diary = controller.createDiary('Custom');
    await tester.pumpWidget(_TestApp(controller: controller));
    await tester.tap(find.byKey(ValueKey<String>('diary-color-${diary.id}')));
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('Custom color'));
    await tester.pumpAndSettle();
    final hexField = find.byKey(const ValueKey<String>('custom-color-hex'));
    await tester.enterText(hexField, 'invalid');
    await tester.pump();
    expect(
      tester
          .widget<FilledButton>(find.widgetWithText(FilledButton, 'Apply'))
          .onPressed,
      isNull,
    );
    await tester.enterText(hexField, '#12ab34');
    await tester.pump();
    await tester.tap(find.text('Apply'));
    await tester.pumpAndSettle();
    expect(controller.value.diaryById(diary.id)!.colorValue, 0xFF12AB34);
    await controller.flush();
    final reloaded = JournalController(store: store);
    addTearDown(reloaded.dispose);
    await reloaded.initialize();
    expect(reloaded.value.diaryById(diary.id)!.colorValue, 0xFF12AB34);

    await tester.tap(find.byKey(ValueKey<String>('diary-color-${diary.id}')));
    await tester.pumpAndSettle();
    expect(find.byTooltip('Current color'), findsOneWidget);
    await tester.tap(find.byTooltip('Custom color'));
    await tester.pumpAndSettle();
    await tester.enterText(hexField, 'FFFFFF');
    await tester.tap(find.text('Cancel').last);
    await tester.pumpAndSettle();
    expect(find.text('Diary color'), findsOneWidget);
    expect(controller.value.diaryById(diary.id)!.colorValue, 0xFF12AB34);
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
  });

  testWidgets('changes a diary color and keeps it after reload', (
    tester,
  ) async {
    final store = MemoryJournalStore();
    final controller = JournalController(store: store);
    addTearDown(controller.dispose);
    final diary = controller.createDiary('2026');
    await tester.pumpWidget(_TestApp(controller: controller));

    expect(find.text('26'), findsOneWidget);
    await tester.tap(find.byKey(ValueKey<String>('diary-color-${diary.id}')));
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('Blue'));
    await tester.pumpAndSettle();
    expect(controller.value.diaryById(diary.id)!.colorValue, 0xFF5285BD);

    await controller.flush();
    final reloaded = JournalController(store: store);
    addTearDown(reloaded.dispose);
    await reloaded.initialize();
    expect(reloaded.value.diaryById(diary.id)!.colorValue, 0xFF5285BD);

    await tester.tap(find.byKey(ValueKey<String>('diary-actions-${diary.id}')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Change color'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    expect(controller.value.diaryById(diary.id)!.colorValue, 0xFF5285BD);
  });

  testWidgets('creates a named diary', (tester) async {
    final controller = _controller();
    addTearDown(controller.dispose);
    await tester.pumpWidget(_TestApp(controller: controller));

    await tester.tap(find.byKey(const ValueKey<String>('create-diary')));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.byKey(const ValueKey<String>('diary-name-field')),
      'Travel',
    );
    await tester.tap(find.byKey(const ValueKey<String>('submit-diary-name')));
    await tester.pumpAndSettle();

    expect(
      controller.value.diaries.map((diary) => diary.name),
      contains('Travel'),
    );
    expect(find.text('Travel'), findsOneWidget);
  });

  testWidgets('deleting a diary moves entries to trash only after choice', (
    tester,
  ) async {
    final controller = _controller();
    addTearDown(controller.dispose);
    final travel = controller.createDiary('Travel');
    final entry = await controller.createDraft(diaryId: travel.id);
    await tester.pumpWidget(_TestApp(controller: controller));

    await tester.tap(
      find.byKey(ValueKey<String>('diary-actions-${travel.id}')),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Delete').last);
    await tester.pumpAndSettle();

    expect(find.text('Move entries'), findsOneWidget);
    expect(find.text('Move entries to trash'), findsOneWidget);
    expect(
      tester
          .widget<FilledButton>(
            find.byKey(const ValueKey<String>('confirm-delete-diary')),
          )
          .onPressed,
      isNull,
    );
    expect(controller.value.diaryById(travel.id), isNotNull);
    expect(controller.value.entryById(entry.id)!.isDeleted, isFalse);

    await tester.tap(find.byKey(const ValueKey<String>('delete-choice-trash')));
    await tester.pump();
    await tester.tap(
      find.byKey(const ValueKey<String>('confirm-delete-diary')),
    );
    await tester.pumpAndSettle();

    expect(controller.value.diaryById(travel.id), isNull);
    expect(controller.value.entryById(entry.id)!.isDeleted, isTrue);
  });
}

JournalController _controller() {
  return JournalController(
    store: MemoryJournalStore(),
    clock: () => DateTime(2026, 8, 23, 10),
    autosaveDelay: Duration.zero,
  );
}

class _TestApp extends StatelessWidget {
  const _TestApp({required this.controller});

  final JournalController controller;

  @override
  Widget build(BuildContext context) {
    return ChangeNotifierProvider<JournalController>.value(
      value: controller,
      child: const MaterialApp(home: DiaryManagerScreen()),
    );
  }
}
