import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/domain/diary.dart';
import 'package:photo_journal/domain/journal_entry.dart';
import 'package:photo_journal/domain/journal_snapshot.dart';
import 'package:photo_journal/features/timeline/timeline_screen.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:provider/provider.dart';

/// Reading a large journal takes hundreds of milliseconds on a device, so the
/// app renders before it finishes. The timeline must not claim the journal is
/// empty while it is still opening.
void main() {
  testWidgets('shows a loading journal, not an empty one, while opening', (
    tester,
  ) async {
    final store = _SlowStore();
    final controller = JournalController(store: store);
    addTearDown(controller.dispose);

    final loading = controller.initialize();
    // The flag is raised before the first await, so the first frame sees it.
    expect(controller.value.isLoading, isTrue);

    await tester.pumpWidget(_app(controller));
    await tester.pump();

    expect(
      find.byKey(const ValueKey<String>('timeline-loading')),
      findsOneWidget,
    );
    expect(find.text('No moments yet'), findsNothing);

    store.release();
    await loading;
    await tester.pumpAndSettle();

    expect(controller.value.isLoading, isFalse);
    expect(find.byKey(const ValueKey<String>('timeline-loading')), findsNothing);
    expect(find.text('A recorded moment'), findsOneWidget);
  });

  testWidgets('a genuinely empty journal still shows the empty state', (
    tester,
  ) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    await controller.initialize();

    await tester.pumpWidget(_app(controller));
    await tester.pumpAndSettle();

    expect(controller.value.isLoading, isFalse);
    expect(find.byKey(const ValueKey<String>('timeline-loading')), findsNothing);
  });

  test('the loading flag is cleared even when the store throws', () async {
    final controller = JournalController(store: _FailingStore());
    addTearDown(controller.dispose);

    await expectLater(controller.initialize(), throwsA(isA<StateError>()));
    expect(controller.value.isLoading, isFalse);
  });
}

Widget _app(JournalController controller) {
  return ChangeNotifierProvider<JournalController>.value(
    value: controller,
    child: MaterialApp(
      home: TimelineScreen(
        photoBuilder: (context, uri) =>
            const ColoredBox(color: Color(0xFF333333)),
      ),
    ),
  );
}

/// Holds the load open so the loading frame can be observed.
class _SlowStore extends MemoryJournalStore {
  _SlowStore();

  final _gate = Completer<void>();

  void release() => _gate.complete();

  @override
  Future<JournalSnapshot?> load() async {
    await _gate.future;
    final when = DateTime(2026, 8, 23, 9);
    return JournalSnapshot(
      diaries: <Diary>[
        Diary(
          id: JournalController.defaultDiaryId,
          name: 'Journal',
          colorValue: 0xFF2196F3,
          createdAt: when,
        ),
      ],
      entries: <JournalEntry>[
        JournalEntry(
          id: 'one',
          diaryId: JournalController.defaultDiaryId,
          occurredAt: when,
          createdAt: when,
          updatedAt: when,
          body: 'A recorded moment',
          photoUris: const <String>['a.png'],
        ),
      ],
    );
  }
}

class _FailingStore extends MemoryJournalStore {
  @override
  Future<JournalSnapshot?> load() async => throw StateError('unreadable');
}
