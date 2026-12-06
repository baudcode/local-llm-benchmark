import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:otterly/domain/domain.dart';
import 'package:otterly/features/today/today_screen.dart';
import 'package:otterly/l10n/generated/app_localizations.dart';
import 'package:otterly/ui/theme/otterly_theme.dart';

void main() {
  testWidgets('logged drinks use configured icons, including archived drinks', (
    tester,
  ) async {
    final now = DateTime.utc(2026, 12, 3, 12);
    const drinks = [
      Drink(
        id: 'tea',
        name: 'Tea',
        iconKey: 'tea',
        colorArgb: 0xffa5d6a7,
        volumeMl: 250,
        isArchived: true,
      ),
      Drink(
        id: 'glass',
        name: 'Glass',
        iconKey: 'glass_large',
        colorArgb: 0xff74d7e4,
        volumeMl: 350,
      ),
    ];
    await tester.pumpWidget(
      _app(
        TodayScreen(
          settings: Settings.defaults(),
          entries: [
            for (final id in ['tea', 'glass', 'missing'])
              IntakeEntry(
                id: id,
                drinkId: id,
                drinkNameAtLog: id,
                colorArgbAtLog: 0xffa5d6a7,
                volumeMl: 250,
                hydrationFactorAtLog: 1,
                loggedAtUtc: now,
                loggedAtOffsetMinutes: 0,
                logDayKey: '2026-12-03',
                source: IntakeSource.quickAdd,
              ),
          ],
          drinks: drinks,
          dailyGoalMl: 2000,
          activityLevel: ActivityLevel.notVery,
          onQuickAdd: (_, __) async {},
          onOpenAdd: () {},
          onEditEntry: (_) {},
          onDeleteEntry: (_) async {},
          onOpenDrinks: () {},
          onActivityLevelChanged: (_) async {},
        ),
      ),
    );
    for (final (id, icon) in [
      ('tea', Icons.emoji_food_beverage_rounded),
      ('glass', Icons.local_drink_rounded),
      ('missing', Icons.water_drop_rounded),
    ]) {
      final row = find.byKey(Key('entry_$id'));
      await tester.ensureVisible(row);
      await tester.pump();
      expect(
        find.descendant(of: row, matching: find.byIcon(icon)),
        findsOneWidget,
      );
    }
  });

  testWidgets('changes today’s activity level from the main screen', (
    tester,
  ) async {
    ActivityLevel? selected;
    await tester.pumpWidget(
      _app(
        TodayScreen(
          settings: Settings.defaults(),
          entries: const [],
          drinks: const [],
          dailyGoalMl: 2000,
          activityLevel: ActivityLevel.notVery,
          onQuickAdd: (_, __) async {},
          onOpenAdd: () {},
          onEditEntry: (_) {},
          onDeleteEntry: (_) async {},
          onOpenDrinks: () {},
          onActivityLevelChanged: (value) async => selected = value,
        ),
      ),
    );

    await tester.ensureVisible(find.byKey(const Key('today_activity_level')));
    await tester.tap(find.byKey(const Key('today_activity_level')));
    await tester.pump(const Duration(milliseconds: 300));
    final activeChoice = find.byKey(const Key('today_activity_active'));
    await tester.ensureVisible(activeChoice);
    await tester.tap(activeChoice);
    await tester.pump(const Duration(milliseconds: 300));

    expect(selected, ActivityLevel.active);
  });

  testWidgets('uses larger quick-add targets', (tester) async {
    const drinks = <Drink>[
      Drink(
        id: 'water-250',
        name: 'Water',
        iconKey: 'water_drop',
        colorArgb: 0xff49b9d1,
        volumeMl: 250,
        isPinned: true,
      ),
      Drink(
        id: 'water-500',
        name: 'Large water',
        iconKey: 'water_drop',
        colorArgb: 0xff4285d4,
        volumeMl: 500,
        isPinned: true,
      ),
    ];
    await tester.pumpWidget(
      _app(
        TodayScreen(
          settings: Settings.defaults(),
          entries: const [],
          drinks: drinks,
          dailyGoalMl: 2000,
          activityLevel: ActivityLevel.notVery,
          onQuickAdd: (_, __) async {},
          onOpenAdd: () {},
          onEditEntry: (_) {},
          onDeleteEntry: (_) async {},
          onOpenDrinks: () {},
          onActivityLevelChanged: (_) async {},
        ),
      ),
    );

    final quickAdd = find.byKey(const Key('quick_add_water-250'));
    expect(tester.getSize(quickAdd), const Size(108, 104));
  });

  testWidgets('does not overflow on a short screen', (tester) async {
    await tester.binding.setSurfaceSize(const Size(360, 480));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await tester.pumpWidget(
      _app(
        TodayScreen(
          settings: Settings.defaults(),
          entries: const [],
          drinks: const [],
          dailyGoalMl: 2000,
          activityLevel: ActivityLevel.notVery,
          onQuickAdd: (_, __) async {},
          onOpenAdd: () {},
          onEditEntry: (_) {},
          onDeleteEntry: (_) async {},
          onOpenDrinks: () {},
          onActivityLevelChanged: (_) async {},
        ),
      ),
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
