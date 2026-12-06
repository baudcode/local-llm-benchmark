import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/app/home_shell.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:provider/provider.dart';

Widget _shellApp(JournalController controller) {
  return ChangeNotifierProvider<JournalController>.value(
    value: controller,
    child: const MaterialApp(home: HomeShell()),
  );
}

void main() {
  testWidgets('the new entry button shows only its icon', (tester) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    await tester.pumpWidget(_shellApp(controller));
    await tester.pumpAndSettle();

    final button = find.byKey(const ValueKey<String>('new-entry'));
    expect(button, findsOneWidget);
    expect(
      find.descendant(of: button, matching: find.byType(Text)),
      findsNothing,
    );
    expect(
      find.descendant(of: button, matching: find.byType(Icon)),
      findsOneWidget,
    );
    expect(find.text('New moment'), findsNothing);
  });

  testWidgets('the journal screen has no Timeline title', (tester) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    await tester.pumpWidget(_shellApp(controller));
    await tester.pumpAndSettle();

    expect(find.text('Timeline'), findsNothing);
  });

  testWidgets('the diary filter label is All', (tester) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    await tester.pumpWidget(_shellApp(controller));
    await tester.pumpAndSettle();

    final filter = find.byKey(const ValueKey<String>('diary-filter'));
    expect(filter, findsOneWidget);
    expect(
      find.descendant(of: filter, matching: find.text('All')),
      findsOneWidget,
    );
    expect(find.text('All diaries'), findsNothing);
  });
}
