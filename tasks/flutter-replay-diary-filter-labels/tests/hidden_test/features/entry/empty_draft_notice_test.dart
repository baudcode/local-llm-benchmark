import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/app/home_shell.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:provider/provider.dart';

void main() {
  testWidgets('leaving an empty new entry says why no entry appeared', (
    tester,
  ) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);

    await tester.pumpWidget(_shellApp(controller));
    await tester.pumpAndSettle();

    await tester.tap(find.byIcon(Icons.add_a_photo_outlined));
    await tester.pumpAndSettle();
    expect(controller.value.entries, hasLength(1));

    tester.state<NavigatorState>(find.byType(Navigator).first).pop();
    await tester.pumpAndSettle();

    expect(controller.value.entries, isEmpty);
    expect(
      find.byKey(const ValueKey<String>('empty-draft-dismissed-notice')),
      findsOneWidget,
    );
    expect(find.text('Draft dismissed because it was empty'), findsOneWidget);
  });

  testWidgets('an entry with a note is kept and raises no notice', (
    tester,
  ) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);

    await tester.pumpWidget(_shellApp(controller));
    await tester.pumpAndSettle();

    await tester.tap(find.byIcon(Icons.add_a_photo_outlined));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField).first, 'A real moment');
    await tester.pump();

    tester.state<NavigatorState>(find.byType(Navigator).first).pop();
    await tester.pumpAndSettle();

    expect(controller.value.entries, hasLength(1));
    expect(controller.value.entries.single.body, 'A real moment');
    expect(find.text('Draft dismissed because it was empty'), findsNothing);
  });

  test('discardEmptyDraft reports whether anything was discarded', () async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);

    final empty = await controller.createDraft();
    expect(controller.discardEmptyDraft(empty.id), isTrue);
    expect(controller.value.entries, isEmpty);

    final written = await controller.createDraft();
    controller.updateEntry(written.id, body: 'Kept');
    expect(controller.discardEmptyDraft(written.id), isFalse);
    expect(controller.value.entries, hasLength(1));

    expect(controller.discardEmptyDraft('never-existed'), isFalse);
  });
}

Widget _shellApp(JournalController controller) {
  return ChangeNotifierProvider<JournalController>.value(
    value: controller,
    child: const MaterialApp(
      home: HomeShell(),
    ),
  );
}
