import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/features/trash/trash_screen.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:provider/provider.dart';

void main() {
  testWidgets('restores a trashed entry', (tester) async {
    final controller = _controller();
    addTearDown(controller.dispose);
    final entry = await controller.createDraft();
    controller.updateEntry(entry.id, body: 'A moment to restore');
    controller.deleteEntry(entry.id);
    await tester.pumpWidget(_TestApp(controller: controller));

    expect(find.text('A moment to restore'), findsOneWidget);
    expect(controller.value.entryById(entry.id)!.isDeleted, isTrue);

    await tester.tap(find.byKey(ValueKey<String>('restore-entry-${entry.id}')));
    await tester.pumpAndSettle();

    expect(controller.value.entryById(entry.id)!.isDeleted, isFalse);
    expect(find.text('Trash is empty'), findsOneWidget);
  });

  testWidgets('empty trash requires confirmation', (tester) async {
    final controller = _controller();
    addTearDown(controller.dispose);
    final entry = await controller.createDraft();
    controller.updateEntry(entry.id, body: 'A moment to permanently remove');
    controller.deleteEntry(entry.id);
    await tester.pumpWidget(_TestApp(controller: controller));

    await tester.tap(find.byKey(const ValueKey<String>('empty-trash')));
    await tester.pumpAndSettle();
    expect(controller.value.entryById(entry.id), isNotNull);
    expect(find.textContaining('This cannot be undone.'), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey<String>('confirm-empty-trash')));
    await tester.pumpAndSettle();

    expect(controller.value.entryById(entry.id), isNull);
    expect(find.text('Trash is empty'), findsOneWidget);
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
      child: const MaterialApp(home: TrashScreen()),
    );
  }
}
