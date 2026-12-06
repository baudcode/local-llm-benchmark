import 'dart:async';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/app/settings_screen.dart';
import 'package:photo_journal/data/journal_store.dart';
import 'package:photo_journal/domain/backup_import_progress.dart';
import 'package:photo_journal/state/journal_controller.dart';
import 'package:provider/provider.dart';

void main() {
  testWidgets('file picker failure shows platform details and native stack', (
    tester,
  ) async {
    final controller = _ImportController();
    addTearDown(controller.dispose);
    const channel = MethodChannel('plugins.flutter.io/file_selector');
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(channel, (
      _,
    ) async {
      throw PlatformException(
        code: 'backup_read_failed',
        message: 'Provider could not read ZIP',
        details: 'java.io.IOException: read failed at BackupPicker.kt:12',
        stacktrace: 'native picker stack at BackupPicker.kt:42',
      );
    });
    addTearDown(
      () => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        channel,
        null,
      ),
    );
    await tester.pumpWidget(
      ChangeNotifierProvider<JournalController>.value(
        value: controller,
        child: const MaterialApp(home: SettingsScreen()),
      ),
    );
    await tester.scrollUntilVisible(
      find.byKey(const Key('import-backup')),
      200,
    );
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('import-backup')));
    await tester.pumpAndSettle();
    expect(find.text('Could not open this backup.'), findsOneWidget);
    final details = tester
        .widget<SelectableText>(
          find.byKey(const Key('backup-import-error-details')),
        )
        .data!;
    expect(details, contains('backup_read_failed'));
    expect(
      details,
      contains('java.io.IOException: read failed at BackupPicker.kt:12'),
    );
    expect(details, contains('Stack trace:'));
    expect(find.text('Importing backup…'), findsNothing);
    await tester.tap(find.text('Close'));
    await tester.pumpAndSettle();
    expect(find.text('Backup import failed'), findsNothing);
  });

  for (final outcome in <String>[
    'success',
    'invalid',
    'failure',
    'storage',
    'platform',
  ]) {
    testWidgets('import progress blocks dismissal and closes on $outcome', (
      tester,
    ) async {
      final controller = _ImportController();
      addTearDown(controller.dispose);
      const channel = MethodChannel('plugins.flutter.io/file_selector');
      tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        channel,
        (_) async => <String>['/tmp/backup.zip'],
      );
      addTearDown(() {
        tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
          channel,
          null,
        );
      });
      await tester.pumpWidget(
        ChangeNotifierProvider<JournalController>.value(
          value: controller,
          child: const MaterialApp(home: SettingsScreen()),
        ),
      );
      await tester.scrollUntilVisible(
        find.byKey(const Key('import-backup')),
        200,
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('import-backup')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('append-backup')));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 400));

      expect(find.text('Importing backup…'), findsOneWidget);
      expect(find.byType(LinearProgressIndicator), findsOneWidget);
      await tester.tapAt(const Offset(5, 5));
      await tester.binding.handlePopRoute();
      await tester.pump();
      expect(find.text('Importing backup…'), findsOneWidget);

      expect(find.text('Reading backup…'), findsOneWidget);
      controller.onProgress!(
        const BackupImportProgress(
          phase: BackupImportPhase.importing,
          processedNotes: 42,
          totalNotes: 100,
        ),
      );
      await tester.pump();
      expect(find.text('Processing note 42 of 100'), findsOneWidget);
      expect(
        tester
            .widget<LinearProgressIndicator>(
              find.byType(LinearProgressIndicator),
            )
            .value,
        0.42,
      );
      controller.onProgress!(
        const BackupImportProgress(
          phase: BackupImportPhase.saving,
          processedNotes: 100,
          totalNotes: 100,
        ),
      );
      await tester.pump();
      expect(find.text('Saving note 100 of 100'), findsOneWidget);
      controller.onProgress!(
        const BackupImportProgress(phase: BackupImportPhase.finishing),
      );
      await tester.pump();
      expect(find.text('Finishing import…'), findsOneWidget);
      expect(find.text('Importing backup…'), findsOneWidget);

      switch (outcome) {
        case 'success':
          controller.result.complete(
            const BackupImportResult(
              importedEntryCount: 3,
              skippedDuplicateCount: 1,
            ),
          );
        case 'invalid':
          controller.result.completeError(
            const FormatException('Invalid ZIP'),
            StackTrace.fromString('import_backup.dart:42'),
          );
        case 'storage':
          controller.result.completeError(
            const FileSystemException(
              'write failed',
              '',
              OSError('No space left on device', 28),
            ),
            StackTrace.fromString('import_backup.dart:42'),
          );
        case 'platform':
          controller.result.completeError(
            PlatformException(
              code: 'database_failed',
              message: 'Native database failure',
              stacktrace: 'native database stack at BackupStore.kt:42',
            ),
            StackTrace.fromString('import_backup.dart:42'),
          );
        case 'failure':
          controller.result.completeError(
            StateError('Import failed'),
            StackTrace.fromString(
              List.generate(100, (i) => 'import_backup.dart:$i').join('\n'),
            ),
          );
      }
      await tester.pumpAndSettle();
      expect(find.text('Importing backup…'), findsNothing);
      expect(
        find.text(switch (outcome) {
          'success' => '3 entries appended; 1 duplicates skipped.',
          'storage' => 'Not enough free space to import this backup.',
          'invalid' => 'That ZIP is not a supported Instant Diary backup.',
          _ => 'Could not import this backup.',
        }),
        findsOneWidget,
      );
      if (outcome != 'success') {
        expect(find.text('Backup import failed'), findsOneWidget);
        final details = tester
            .widget<SelectableText>(
              find.byKey(const Key('backup-import-error-details')),
            )
            .data!;
        expect(details, contains('import_backup.dart:42'));
        expect(
          details,
          contains(switch (outcome) {
            'invalid' => 'FormatException: Invalid ZIP',
            'storage' => 'No space left on device',
            'platform' => 'Native database failure',
            _ => 'Bad state: Import failed',
          }),
        );
        if (outcome == 'platform') {
          expect(details, contains('Platform stack trace:'));
          expect(
            details,
            contains('native database stack at BackupStore.kt:42'),
          );
        }
        if (outcome == 'failure')
          expect(details, contains('import_backup.dart:99'));
        String? copied;
        tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
          SystemChannels.platform,
          (call) async {
            if (call.method == 'Clipboard.setData')
              copied = (call.arguments as Map)['text'] as String;
            return null;
          },
        );
        addTearDown(
          () => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
            SystemChannels.platform,
            null,
          ),
        );
        await tester.tap(find.text('Copy error'));
        await tester.pump();
        expect(copied, contains(details));
        await tester.tap(find.text('Close'));
        await tester.pumpAndSettle();
        expect(find.text('Backup import failed'), findsNothing);
      }
      final button = tester.widget<OutlinedButton>(
        find.byKey(const Key('import-backup')),
      );
      expect(button.onPressed, isNotNull);
    });
  }
}

class _ImportController extends JournalController {
  _ImportController() : super(store: MemoryJournalStore());

  final result = Completer<BackupImportResult>();
  void Function(BackupImportProgress)? onProgress;

  @override
  bool get canTransferBackups => true;

  @override
  Future<BackupImportResult> importBackup(
    File file, {
    required BackupImportMode mode,
    void Function(BackupImportProgress)? onProgress,
  }) {
    this.onProgress = onProgress;
    return result.future;
  }
}
