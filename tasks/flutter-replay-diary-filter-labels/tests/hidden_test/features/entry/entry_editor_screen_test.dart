import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:image/image.dart' as img;
import 'package:image_picker_platform_interface/image_picker_platform_interface.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/app/home_shell.dart';
import 'package:photo_journal/domain/diary.dart';
import 'package:photo_journal/domain/journal_snapshot.dart';
import 'package:photo_journal/features/entry/entry_editor_screen.dart';
import 'package:photo_journal/features/photos/photo_viewer_screen.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:provider/provider.dart';

void main() {
  testWidgets('copies the latest note before autosave completes', (
    tester,
  ) async {
    final controller = JournalController(
      store: MemoryJournalStore(),
      autosaveDelay: const Duration(days: 1),
    );
    addTearDown(controller.dispose);
    final entry = await controller.createDraft();
    final clipboardWrites = <String>[];
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
      SystemChannels.platform,
      (call) async {
        if (call.method == 'Clipboard.setData') {
          clipboardWrites.add((call.arguments as Map)['text'] as String);
        }
        return null;
      },
    );
    addTearDown(
      () => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        SystemChannels.platform,
        null,
      ),
    );

    await tester.pumpWidget(
      _testApp(controller: controller, entryId: entry.id),
    );
    expect(
      tester
          .widget<IconButton>(find.byKey(const Key('copyEntryTextButton')))
          .onPressed,
      isNull,
    );

    const note =
        'Holo Taco "Absolutely Cooked"\nRing finger: Reflective Taco ✨';
    await tester.enterText(find.byKey(const Key('entryBodyField')), note);
    await tester.pump();
    await tester.tap(find.byKey(const Key('copyEntryTextButton')));
    await tester.pump();

    expect(clipboardWrites, [note]);
    expect(find.text('Text copied'), findsOneWidget);
    expect(controller.value.entryById(entry.id)!.body, note);
    await tester.pumpWidget(const SizedBox());
    await tester.pump();
  });

  testWidgets(
    'attaches a portrait crop without rotating the photo',
    (tester) async {
      await tester.binding.setSurfaceSize(const Size(440, 850));
      addTearDown(() => tester.binding.setSurfaceSize(null));
      final directory = Directory.systemTemp.createTempSync(
        'portrait_crop_test',
      );
      addTearDown(() => directory.deleteSync(recursive: true));
      final source = File('${directory.path}/source.png');
      source.writeAsBytesSync(img.encodePng(img.Image(width: 80, height: 120)));
      final previousPicker = ImagePickerPlatform.instance;
      ImagePickerPlatform.instance = _CropTestImagePicker(source.path);
      addTearDown(() => ImagePickerPlatform.instance = previousPicker);
      final controller = JournalController(store: MemoryJournalStore());
      addTearDown(controller.dispose);
      await tester.pumpWidget(_testApp(controller: controller));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('addPhotoButton')));
      await tester.pumpAndSettle();
      await tester.runAsync(() async {
        await tester.tap(find.byKey(const Key('choosePhotosOption')));
        await Future<void>.delayed(const Duration(milliseconds: 100));
      });
      for (var attempt = 0; attempt < 20; attempt++) {
        await tester.pump(const Duration(milliseconds: 100));
        if (find
                .byKey(const Key('cropOrientationSelector'))
                .evaluate()
                .isNotEmpty &&
            find.byType(CircularProgressIndicator).evaluate().isEmpty)
          break;
        await tester.runAsync(() async {
          await Future<void>.delayed(const Duration(milliseconds: 50));
        });
      }

      await tester.binding.setSurfaceSize(const Size(400, 850));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('cropOrientationSelector')));
      await tester.pumpAndSettle();
      expect(find.text('3:4'), findsOneWidget);
      expect(find.text('9:16'), findsOneWidget);
      expect(find.text('2:3'), findsOneWidget);
      // Changing the ratio must retain portrait orientation.
      await tester.tap(find.text('2:3'));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);

      await tester.runAsync(() async {
        await tester.tap(find.byKey(const Key('useCroppedPhotoButton')));
      });
      for (var attempt = 0; attempt < 100; attempt++) {
        await tester.pump(const Duration(milliseconds: 100));
        if (controller.value.entries.single.photoUris.isNotEmpty) break;
        await tester.runAsync(() async {
          await Future<void>.delayed(const Duration(milliseconds: 50));
        });
      }
      await tester.pumpAndSettle();
      final savedPath = controller.value.entries.single.photoUris.single;
      addTearDown(() => File(savedPath).deleteSync());
      final saved = img.decodeJpg(File(savedPath).readAsBytesSync())!;
      expect(saved.width, 80);
      expect(saved.height, 120);
      expect(find.text('Crop photo'), findsNothing);
    },
    variant: const TargetPlatformVariant(<TargetPlatform>{
      TargetPlatform.android,
      TargetPlatform.macOS,
    }),
  );
  testWidgets(
    'new moment from a selected calendar day uses the current date and time',
    (tester) async {
      await tester.binding.setSurfaceSize(const Size(800, 900));
      addTearDown(() => tester.binding.setSurfaceSize(null));
      var now = DateTime.now();
      final controller = JournalController(
        store: MemoryJournalStore(),
        clock: () => now,
      );
      addTearDown(controller.dispose);
      final diary = controller.createDiary('Travel');
      controller.selectDiary(diary.id);
      await controller.flush();
      await tester.pumpWidget(
        ChangeNotifierProvider<JournalController>.value(
          value: controller,
          child: const MaterialApp(home: HomeShell()),
        ),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.text('Calendar').last);
      await tester.pumpAndSettle();
      final selectedDay = DateTime(now.year, now.month, now.day == 1 ? 2 : 1);
      final dateKey =
          '${selectedDay.year}-${selectedDay.month.toString().padLeft(2, '0')}-${selectedDay.day.toString().padLeft(2, '0')}';
      await tester.tap(find.byKey(ValueKey<String>('calendar-day-$dateKey')));
      await tester.pumpAndSettle();
      now = now.add(const Duration(minutes: 5));
      await tester.tap(find.byKey(const Key('new-entry')));
      await tester.pumpAndSettle();
      final draft = controller.value.entries.single;
      expect(draft.occurredAt, now);
      expect(draft.createdAt, now);
      expect(draft.diaryId, diary.id);
      expect(
        tester
            .widget<DropdownButtonFormField<String>>(
              find.byKey(const Key('entryDiaryPicker')),
            )
            .initialValue,
        diary.id,
      );
    },
  );
  testWidgets(
    'new moment defaults to the main view diary and permits another choice',
    (tester) async {
      final store = MemoryJournalStore();
      final controller = JournalController(store: store);
      addTearDown(controller.dispose);
      final travel = controller.createDiary('Travel');
      final other = controller.createDiary('Other');
      controller.selectDiary(travel.id);
      await controller.flush();
      await tester.pumpWidget(
        ChangeNotifierProvider<JournalController>.value(
          value: controller,
          child: const MaterialApp(home: HomeShell()),
        ),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('new-entry')));
      await tester.pumpAndSettle();
      final picker = tester.widget<DropdownButtonFormField<String>>(
        find.byKey(const Key('entryDiaryPicker')),
      );
      expect(picker.initialValue, travel.id);
      final draft = controller.value.entries.single;
      expect(draft.diaryId, travel.id);
      await tester.enterText(
        find.byKey(const Key('entryBodyField')),
        'A travel moment',
      );
      await tester.ensureVisible(find.byKey(const Key('entryDiaryPicker')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('entryDiaryPicker')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Other').last);
      await tester.pumpAndSettle();
      expect(controller.value.entryById(draft.id)!.diaryId, other.id);
      await controller.flush();
      expect(store.snapshot!.entries.single.diaryId, other.id);
      expect(controller.value.selectedDiaryId, travel.id);
    },
  );
  testWidgets('opens a transient draft and discards it when left empty', (
    WidgetTester tester,
  ) async {
    final store = MemoryJournalStore();
    final controller = JournalController(
      store: store,
      clock: () => DateTime(2024, 4, 15, 9, 30),
    );
    addTearDown(controller.dispose);

    await tester.pumpWidget(_testApp(controller: controller));
    await tester.pumpAndSettle();

    expect(controller.value.entries, hasLength(1));
    expect(store.snapshot, isNull);
    expect(store.saveCount, 0);
    expect(find.byKey(const Key('entryBodyField')), findsOneWidget);
    expect(
      find.text('Capture a new photo or choose one from your library.'),
      findsOneWidget,
    );
    expect(find.byKey(const Key('saveEntryButton')), findsOneWidget);

    await tester.tap(find.byKey(const Key('addPhotoButton')));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('takePhotoOption')), findsOneWidget);
    expect(find.byKey(const Key('choosePhotosOption')), findsOneWidget);
    await tester.tapAt(const Offset(8, 80));
    await tester.pumpAndSettle();

    await tester.pumpWidget(const SizedBox());
    await tester.pump();
    expect(controller.value.entries, isEmpty);
    expect(store.snapshot?.entries, isEmpty);
  });

  testWidgets('body and diary edits update immediately and debounce one save', (
    WidgetTester tester,
  ) async {
    final store = MemoryJournalStore();
    final controller = JournalController(
      store: store,
      clock: () => DateTime(2024, 4, 15, 9, 30),
      autosaveDelay: const Duration(seconds: 1),
    );
    addTearDown(controller.dispose);
    final travelDiary = controller.createDiary('Travel');
    final entry = await controller.createDraft();
    await controller.flush();
    final savesBeforeEditing = store.saveCount;

    await tester.pumpWidget(
      _testApp(controller: controller, entryId: entry.id),
    );
    await tester.pump();

    await tester.enterText(
      find.byKey(const Key('entryBodyField')),
      'A quiet train ride home.',
    );
    await tester.tap(find.byKey(const Key('entryDiaryPicker')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Travel').last);
    await tester.pump();

    final edited = controller.value.entryById(entry.id)!;
    expect(edited.body, 'A quiet train ride home.');
    expect(edited.diaryId, travelDiary.id);
    expect(store.saveCount, savesBeforeEditing);

    await tester.pump(const Duration(milliseconds: 999));
    expect(store.saveCount, savesBeforeEditing);

    await tester.pump(const Duration(milliseconds: 2));
    await tester.pump();
    expect(store.saveCount, savesBeforeEditing + 1);
    expect(store.snapshot!.entries.single.body, 'A quiet train ride home.');
    expect(store.snapshot!.entries.single.diaryId, travelDiary.id);
  });

  testWidgets('a new moment omits archived diaries and has no diary selected', (
    WidgetTester tester,
  ) async {
    final now = DateTime(2024, 4, 15, 9, 30);
    final store = MemoryJournalStore()
      ..snapshot = JournalSnapshot(
        diaries: <Diary>[
          Diary(
            id: 'archived',
            name: 'Archived',
            colorValue: 0xFFDB6D98,
            createdAt: now,
            isArchived: true,
          ),
          Diary(
            id: 'open',
            name: 'Open',
            colorValue: 0xFF2F7C70,
            createdAt: now,
          ),
        ],
        entries: const [],
      );
    final controller = JournalController(store: store, clock: () => now);
    addTearDown(controller.dispose);
    await controller.initialize();

    await tester.pumpWidget(_testApp(controller: controller));
    await tester.pumpAndSettle();

    final picker = tester.widget<DropdownButtonFormField<String>>(
      find.byKey(const Key('entryDiaryPicker')),
    );
    expect(picker.initialValue, isNull);

    await tester.tap(find.byKey(const Key('entryDiaryPicker')));
    await tester.pumpAndSettle();
    expect(find.text('Open'), findsOneWidget);
    expect(find.text('Archived'), findsNothing);
  });

  testWidgets('date picker backdates while preserving the entry time', (
    WidgetTester tester,
  ) async {
    final store = MemoryJournalStore();
    final controller = JournalController(
      store: store,
      clock: () => DateTime(2024, 4, 15, 9, 30),
    );
    addTearDown(controller.dispose);
    final entry = await controller.createDraft();

    await tester.pumpWidget(
      _testApp(controller: controller, entryId: entry.id),
    );
    await tester.pump();

    await tester.drag(find.byType(ListView), const Offset(0, -500));
    await tester.pump();
    expect(find.text('Apr 15, 2024'), findsOneWidget);
    expect(find.text('9:30 AM'), findsOneWidget);

    await tester.tap(find.byKey(const Key('entryDateButton')));
    await tester.pumpAndSettle();
    final dayTen = find.descendant(
      of: find.byType(DatePickerDialog),
      matching: find.text('10'),
    );
    await tester.tap(dayTen);
    await tester.tap(find.text('OK'));
    await tester.pumpAndSettle();

    final backdated = controller.value.entryById(entry.id)!;
    expect(backdated.occurredAt, DateTime(2024, 4, 10, 9, 30));
    expect(find.text('Apr 10, 2024'), findsOneWidget);
    expect(find.text('9:30 AM'), findsOneWidget);
  });

  testWidgets(
    'leaving the editor flushes pending changes while Save remains available',
    (WidgetTester tester) async {
      final store = MemoryJournalStore();
      final controller = JournalController(
        store: store,
        clock: () => DateTime(2024, 4, 15, 9, 30),
        autosaveDelay: const Duration(days: 1),
      );
      addTearDown(controller.dispose);
      final entry = await controller.createDraft();
      final savesBeforeEditing = store.saveCount;

      await tester.pumpWidget(
        _testApp(controller: controller, entryId: entry.id),
      );
      await tester.enterText(
        find.byKey(const Key('entryBodyField')),
        'Flushed when leaving',
      );
      expect(store.saveCount, savesBeforeEditing);

      await tester.pumpWidget(const SizedBox());
      await tester.pump();
      await tester.pump();

      expect(store.saveCount, savesBeforeEditing + 1);
      expect(store.snapshot!.entries.single.body, 'Flushed when leaving');
      expect(find.byKey(const Key('saveEntryButton')), findsNothing);
    },
  );

  testWidgets('Delete moves an entry to trash and closes the editor', (
    WidgetTester tester,
  ) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    final entry = await controller.createDraft();
    controller.updateEntry(entry.id, body: 'No longer needed');

    await tester.pumpWidget(
      _testApp(controller: controller, entryId: entry.id),
    );
    expect(
      find.descendant(
        of: find.byType(AppBar),
        matching: find.byKey(
          const Key('deleteEntryButton'),
          skipOffstage: false,
        ),
      ),
      findsNothing,
    );
    await tester.drag(find.byType(ListView), const Offset(0, -1000));
    await tester.pump();
    await tester.tap(find.byKey(const Key('deleteEntryButton')));
    await tester.pump();
    await tester.pump();

    expect(controller.value.entryById(entry.id)!.isDeleted, isTrue);
  });

  testWidgets('Save flushes the entry and returns to the previous screen', (
    tester,
  ) async {
    final store = MemoryJournalStore();
    final controller = JournalController(
      store: store,
      autosaveDelay: const Duration(days: 1),
    );
    addTearDown(controller.dispose);
    final entry = await controller.createDraft();
    await controller.flush();
    final savesBeforeEditing = store.saveCount;

    await tester.pumpWidget(
      ChangeNotifierProvider<JournalController>.value(
        value: controller,
        child: MaterialApp(
          theme: ThemeData(useMaterial3: true),
          home: Builder(
            builder: (context) => FilledButton(
              key: const Key('openEntryEditorButton'),
              onPressed: () => Navigator.of(context).push<void>(
                MaterialPageRoute<void>(
                  builder: (context) => EntryEditorScreen(entryId: entry.id),
                ),
              ),
              child: const Text('Open entry'),
            ),
          ),
        ),
      ),
    );
    await tester.tap(find.byKey(const Key('openEntryEditorButton')));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.byKey(const Key('entryBodyField')),
      'Save this immediately',
    );
    await tester.drag(find.byType(ListView), const Offset(0, -1000));
    await tester.pump();
    expect(find.text('Saving automatically…'), findsOneWidget);

    await tester.tap(find.byKey(const Key('saveEntryButton')));
    await tester.pumpAndSettle();

    expect(store.saveCount, savesBeforeEditing + 1);
    expect(store.snapshot!.entries.single.body, 'Save this immediately');
    expect(find.byKey(const Key('entryBodyField')), findsNothing);
    expect(find.byKey(const Key('openEntryEditorButton')), findsOneWidget);
  });

  testWidgets('an autosave confirms after storage completes', (tester) async {
    final controller = JournalController(
      store: MemoryJournalStore(),
      autosaveDelay: const Duration(seconds: 1),
    );
    addTearDown(controller.dispose);
    final entry = await controller.createDraft();
    await controller.flush();

    await tester.pumpWidget(
      _testApp(controller: controller, entryId: entry.id),
    );
    await tester.enterText(
      find.byKey(const Key('entryBodyField')),
      'Saved by the debounce',
    );
    await tester.drag(find.byType(ListView), const Offset(0, -1000));
    await tester.pump();
    expect(find.text('Saving automatically…'), findsOneWidget);

    await tester.pump(const Duration(seconds: 1));
    await tester.pump();

    expect(find.text('Saved automatically'), findsOneWidget);
  });

  testWidgets('shows existing single and multi-photo attachments', (
    WidgetTester tester,
  ) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    final entry = await controller.createDraft();
    controller.updateEntry(
      entry.id,
      photoUris: const <String>['/missing/one.png', '/missing/two.png'],
    );

    await tester.pumpWidget(
      _testApp(controller: controller, entryId: entry.id),
    );
    await tester.pump();

    expect(
      find.byKey(const ValueKey<String>('entry-photo-gallery')),
      findsOneWidget,
    );
    expect(find.text('Photo 1 of 2'), findsOneWidget);
    expect(find.text('Add a photo'), findsNothing);
    expect(find.byKey(const Key('addPhotoButton')), findsOneWidget);
  });

  testWidgets('shows a newly appended photo immediately', (tester) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    final entry = await controller.createDraft();
    controller.updateEntry(
      entry.id,
      photoUris: const <String>['/missing/one.png'],
    );

    await tester.pumpWidget(
      _testApp(controller: controller, entryId: entry.id),
    );
    await tester.pump();

    controller.updateEntry(
      entry.id,
      photoUris: const <String>['/missing/one.png', '/missing/two.png'],
    );
    await tester.pump();
    await tester.pump();

    expect(find.text('Photo 2 of 2'), findsOneWidget);
  });

  testWidgets('confirms before deleting the currently shown photo', (
    tester,
  ) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    final entry = await controller.createDraft();
    controller.updateEntry(
      entry.id,
      photoUris: const <String>['/missing/one.png', '/missing/two.png'],
    );

    await tester.pumpWidget(
      _testApp(controller: controller, entryId: entry.id),
    );
    await tester.pump();
    await tester.tap(find.byKey(const Key('deletePhotoButton')));
    await tester.pumpAndSettle();

    expect(find.text('Delete photo?'), findsOneWidget);
    expect(controller.value.entryById(entry.id)!.photoUris, hasLength(2));

    await tester.tap(find.byKey(const Key('confirmDeletePhotoButton')));
    await tester.pumpAndSettle();

    expect(controller.value.entryById(entry.id)!.photoUris, const <String>[
      '/missing/two.png',
    ]);
  });

  testWidgets('tapping a photo opens the fullscreen viewer on that photo', (
    tester,
  ) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    final entry = await controller.createDraft();
    controller.updateEntry(
      entry.id,
      photoUris: const <String>['/missing/one.png', '/missing/two.png'],
    );

    await tester.pumpWidget(
      _testApp(controller: controller, entryId: entry.id),
    );
    await tester.pump();

    await tester.tap(find.byKey(const ValueKey<String>('entry-photo-open-0')));
    await tester.pumpAndSettle();

    expect(find.byType(PhotoViewerScreen), findsOneWidget);
    expect(find.text('1 of 2'), findsOneWidget);

    final viewer = tester.widget<PhotoViewerScreen>(
      find.byType(PhotoViewerScreen),
    );
    expect(viewer.photoUris, const <String>[
      '/missing/one.png',
      '/missing/two.png',
    ]);
    expect(viewer.initialIndex, 0);
  });

  testWidgets('the viewer opens on the photo the carousel is showing', (
    tester,
  ) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    final entry = await controller.createDraft();
    controller.updateEntry(
      entry.id,
      photoUris: const <String>['/missing/one.png', '/missing/two.png'],
    );

    await tester.pumpWidget(
      _testApp(controller: controller, entryId: entry.id),
    );
    await tester.pump();

    await tester.fling(
      find.byKey(const ValueKey<String>('entry-photo-gallery')),
      const Offset(-400, 0),
      1000,
    );
    await tester.pumpAndSettle();
    expect(find.text('Photo 2 of 2'), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey<String>('entry-photo-open-1')));
    await tester.pumpAndSettle();

    expect(
      tester
          .widget<PhotoViewerScreen>(find.byType(PhotoViewerScreen))
          .initialIndex,
      1,
    );
  });

  testWidgets('deleting a photo still works and does not open the viewer', (
    tester,
  ) async {
    final controller = JournalController(store: MemoryJournalStore());
    addTearDown(controller.dispose);
    final entry = await controller.createDraft();
    controller.updateEntry(
      entry.id,
      photoUris: const <String>['/missing/one.png', '/missing/two.png'],
    );

    await tester.pumpWidget(
      _testApp(controller: controller, entryId: entry.id),
    );
    await tester.pump();

    await tester.tap(find.byKey(const Key('deletePhotoButton')));
    await tester.pumpAndSettle();

    expect(find.byType(PhotoViewerScreen), findsNothing);
    expect(find.text('Delete photo?'), findsOneWidget);
  });
}

Widget _testApp({required JournalController controller, String? entryId}) {
  return ChangeNotifierProvider<JournalController>.value(
    value: controller,
    child: MaterialApp(
      theme: ThemeData(useMaterial3: true),
      home: EntryEditorScreen(entryId: entryId),
    ),
  );
}

class _CropTestImagePicker extends ImagePickerPlatform {
  _CropTestImagePicker(this.path);

  final String path;

  @override
  Future<List<XFile>> getMultiImageWithOptions({
    MultiImagePickerOptions options = const MultiImagePickerOptions(),
  }) async => <XFile>[XFile(path)];
}
