import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:otterly/domain/domain.dart';
import 'package:otterly/features/history/history_screen.dart';
import 'package:otterly/l10n/generated/app_localizations.dart';
import 'package:otterly/ui/theme/otterly_theme.dart';

void main() {
  testWidgets('shows a compact daily hydration total below the calendar', (
    tester,
  ) async {
    final now = DateTime.now();
    final dayKey =
        '${now.year.toString().padLeft(4, '0')}-${now.month.toString().padLeft(2, '0')}-${now.day.toString().padLeft(2, '0')}';

    await tester.pumpWidget(
      _app(
        HistoryScreen(
          settings: Settings.defaults(),
          entries: const [],
          summaries: [
            DailySummary(
              logDayKey: dayKey,
              totalCountedMl: 2550,
              goalMlThatDay: 2400,
              goalMet: true,
              activityLevel: ActivityLevel.active,
            ),
          ],
          onEditEntry: (_) {},
          onDeleteEntry: (_) async {},
        ),
      ),
    );
    await tester.pump();

    expect(find.byKey(Key('calendar_activity_$dayKey')), findsOneWidget);
    await tester.drag(find.byType(ListView), const Offset(0, -400));
    await tester.pump();
    expect(find.byKey(const Key('history_daily_total')), findsOneWidget);
    expect(
      find.byKey(const Key('history_activity_adjustment')),
      findsOneWidget,
    );
    expect(find.text('2550 ml'), findsOneWidget);
    expect(
      find.text(
        MaterialLocalizations.of(
          tester.element(find.byType(Scaffold)),
        ).formatFullDate(now),
      ),
      findsNothing,
    );
    expect(tester.takeException(), isNull);
  });
}

Widget _app(Widget home) => MaterialApp(
  theme: OtterlyTheme.light,
  localizationsDelegates: AppLocalizations.localizationsDelegates,
  supportedLocales: AppLocalizations.supportedLocales,
  home: home,
);
