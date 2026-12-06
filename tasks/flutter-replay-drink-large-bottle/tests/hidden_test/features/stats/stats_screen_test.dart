import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:otterly/domain/domain.dart';
import 'package:otterly/features/stats/stats_screen.dart';
import 'package:otterly/l10n/generated/app_localizations.dart';
import 'package:otterly/ui/theme/otterly_theme.dart';

void main() {
  testWidgets('shows a friendly empty state without invalid metrics', (
    tester,
  ) async {
    await tester.pumpWidget(
      _app(
        StatsScreen(
          period: StatsPeriod.week,
          anchorDate: DateTime(2026, 8, 23),
          summaries: const [],
          entries: const [],
          unit: VolumeUnit.ml,
          onPeriodChanged: (_) {},
        ),
      ),
    );
    await tester.pump();

    expect(find.byKey(const Key('stats_empty')), findsOneWidget);
    expect(find.textContaining('NaN'), findsNothing);
    expect(find.textContaining('Infinity'), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets(
    'renders computed metrics, chart, breakdown and period callback',
    (tester) async {
      StatsPeriod? selected;
      final summaries = [
        _summary('2026-08-17', 1000, false, activity: ActivityLevel.active),
        _summary('2026-08-18', 1800, true, goal: 1800),
        _summary('2026-08-19', 2000, true),
      ];
      final entries = [
        _entry('a', 'water', 'Water', 800, const Color(0xFF18A7AE)),
        _entry('b', 'coffee', 'Coffee', 200, const Color(0xFFE59354)),
      ];

      await tester.pumpWidget(
        _app(
          StatsScreen(
            period: StatsPeriod.week,
            anchorDate: DateTime(2026, 8, 19),
            summaries: summaries,
            entries: entries,
            unit: VolumeUnit.ml,
            onPeriodChanged: (value) => selected = value,
          ),
        ),
      );
      await tester.pump();

      expect(find.byKey(const Key('stats_chart')), findsOneWidget);
      expect(
        find.byKey(const ValueKey('compact_hydration_chart_y_axis')),
        findsOneWidget,
      );
      expect(find.text('1600 ml'), findsOneWidget);
      expect(find.text('67%'), findsOneWidget);

      await tester.tap(find.text('Month'));
      await tester.pump();
      expect(selected, StatsPeriod.month);

      await tester.drag(find.byType(CustomScrollView), const Offset(0, -260));
      await tester.pump();
      expect(
        find.byKey(const Key('stats_activity_adjustments')),
        findsOneWidget,
      );

      await tester.drag(find.byType(CustomScrollView), const Offset(0, -500));
      await tester.pump();
      expect(find.byKey(const Key('stats_drink_water')), findsOneWidget);
      expect(find.text('Water'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );
}

DailySummary _summary(
  String key,
  int total,
  bool met, {
  int goal = 2000,
  ActivityLevel activity = ActivityLevel.notVery,
}) {
  return DailySummary(
    logDayKey: key,
    totalCountedMl: total,
    goalMlThatDay: goal,
    goalMet: met,
    activityLevel: activity,
  );
}

IntakeEntry _entry(
  String id,
  String drinkId,
  String name,
  int volume,
  Color color,
) {
  return IntakeEntry(
    id: id,
    drinkId: drinkId,
    drinkNameAtLog: name,
    colorArgbAtLog: color.toARGB32(),
    volumeMl: volume,
    hydrationFactorAtLog: 1,
    loggedAtUtc: DateTime.utc(2026, 8, 19, 12),
    loggedAtOffsetMinutes: 0,
    logDayKey: '2026-08-19',
    source: IntakeSource.app,
  );
}

Widget _app(Widget home) => MaterialApp(
  theme: OtterlyTheme.light,
  localizationsDelegates: AppLocalizations.localizationsDelegates,
  supportedLocales: AppLocalizations.supportedLocales,
  home: home,
);
