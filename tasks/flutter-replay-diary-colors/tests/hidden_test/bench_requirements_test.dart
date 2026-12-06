import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/features/diaries/diary_manager_screen.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:provider/provider.dart';

void main() {
  testWidgets('the create button has the short label New', (tester) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    controller.createDiary('Travel');
    await tester.pumpWidget(
      ChangeNotifierProvider<JournalController>.value(
        value: controller,
        child: const MaterialApp(home: DiaryManagerScreen()),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('New'), findsOneWidget);
    expect(find.text('New diary'), findsNothing);
    await controller.flush();
  });

  testWidgets('a year diary shows its last two digits, other names one letter', (
    tester,
  ) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    controller.createDiary('2024');
    controller.createDiary('Travel');
    await tester.pumpWidget(
      ChangeNotifierProvider<JournalController>.value(
        value: controller,
        child: const MaterialApp(home: DiaryManagerScreen()),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('24'), findsOneWidget);
    expect(find.text('T'), findsOneWidget);
    await controller.flush();
  });
}
