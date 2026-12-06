import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/features/entry/entry_editor_screen.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:provider/provider.dart';

void main() {
  testWidgets('popping the editor discards an empty draft without notifying '
      'listeners during unmount', (WidgetTester tester) async {
    final store = MemoryJournalStore();
    final controller = JournalController(
      store: store,
      clock: () => DateTime(2024, 4, 15, 9, 30),
    );
    addTearDown(controller.dispose);

    await tester.pumpWidget(
      ChangeNotifierProvider<JournalController>.value(
        value: controller,
        child: MaterialApp(
          theme: ThemeData(useMaterial3: true),
          home: Builder(
            builder: (BuildContext context) => Scaffold(
              body: Center(
                child: ElevatedButton(
                  key: const Key('openEditor'),
                  onPressed: () => Navigator.of(context).push(
                    MaterialPageRoute<void>(
                      builder: (_) => const EntryEditorScreen(),
                    ),
                  ),
                  child: const Text('open'),
                ),
              ),
            ),
          ),
        ),
      ),
    );

    await tester.tap(find.byKey(const Key('openEditor')));
    await tester.pumpAndSettle();
    expect(controller.value.entries, hasLength(1));

    // Leave the editor the way a user does: pop the route while the provider
    // above it stays mounted, so its listener is still live during unmount.
    tester.state<NavigatorState>(find.byType(Navigator).first).pop();
    await tester.pumpAndSettle();

    expect(tester.takeException(), isNull);
    expect(controller.value.entries, isEmpty);
  });
}
