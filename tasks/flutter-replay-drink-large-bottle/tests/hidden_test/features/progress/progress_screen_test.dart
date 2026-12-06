import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:otterly/domain/domain.dart';
import 'package:otterly/features/progress/progress_screen.dart';
import 'package:otterly/l10n/generated/app_localizations.dart';
import 'package:otterly/ui/theme/otterly_theme.dart';

void main() {
  testWidgets('shows selected mascot, streak metrics and badge states', (
    tester,
  ) async {
    var settingsOpened = false;
    MilestoneBadge? tappedBadge;
    await tester.pumpWidget(
      _app(
        ProgressScreen(
          streak: const StreakResult(
            current: 7,
            longest: 12,
            completedDays: 18,
          ),
          selectedMascot: MascotCharacter.capybara,
          mascotMotion: MascotMotion.off,
          todayProgress: .8,
          onOpenMascotSettings: () => settingsOpened = true,
          onBadgeTap: (badge) => tappedBadge = badge,
          badges: const [
            MilestonePresentation(
              badge: MilestoneBadge.firstGoal,
              title: 'First splash',
              description: 'Reach your daily goal once.',
              icon: Icons.water_drop_rounded,
              unlocked: true,
            ),
            MilestonePresentation(
              badge: MilestoneBadge.sevenDayStreak,
              title: 'River week',
              description: 'Keep a seven day streak.',
              icon: Icons.local_fire_department_rounded,
              unlocked: false,
            ),
          ],
        ),
      ),
    );
    await tester.pump();

    expect(find.byKey(const Key('progress_mascot')), findsOneWidget);
    expect(find.text('7 days'), findsOneWidget);
    expect(find.text('12'), findsOneWidget);

    await tester.tap(find.byKey(const Key('progress_open_mascot_settings')));
    expect(settingsOpened, isTrue);

    await tester.scrollUntilVisible(
      find.byKey(const Key('progress_badge_firstGoal')),
      240,
    );
    await tester.tap(find.byKey(const Key('progress_badge_firstGoal')));
    expect(tappedBadge, MilestoneBadge.firstGoal);
    expect(find.bySemanticsLabel('River week, locked'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}

Widget _app(Widget home) => MaterialApp(
  theme: OtterlyTheme.light,
  localizationsDelegates: AppLocalizations.localizationsDelegates,
  supportedLocales: AppLocalizations.supportedLocales,
  home: home,
);
