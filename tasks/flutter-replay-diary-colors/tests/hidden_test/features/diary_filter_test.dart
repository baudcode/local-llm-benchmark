import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/features/timeline/timeline_screen.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:provider/provider.dart';

void main() {
  testWidgets('filters the timeline by diary and returns to all diaries', (
    tester,
  ) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    final travel = controller.createDiary('Travel');
    final everydayEntry = await controller.createDraft();
    controller.updateEntry(everydayEntry.id, body: 'Everyday memory');
    final travelEntry = await controller.createDraft(diaryId: travel.id);
    controller.updateEntry(travelEntry.id, body: 'Travel memory');

    await tester.pumpWidget(
      ChangeNotifierProvider<JournalController>.value(
        value: controller,
        child: const MaterialApp(home: TimelineScreen()),
      ),
    );
    await tester.pump();

    expect(find.text('Everyday memory'), findsOneWidget);
    expect(find.text('Travel memory'), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey<String>('diary-filter')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Travel').last);
    await tester.pumpAndSettle();

    expect(find.text('Everyday memory'), findsNothing);
    expect(find.text('Travel memory'), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey<String>('diary-filter')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('All').last);
    await tester.pumpAndSettle();

    expect(find.text('Everyday memory'), findsOneWidget);
    expect(find.text('Travel memory'), findsOneWidget);
  });
}
