import 'package:flutter_test/flutter_test.dart';
import 'package:otterly/domain/domain.dart';

void main() {
  test('log day is frozen relative to the configured rollover', () {
    expect(
      LogDayResolver.resolve(
        DateTime(2026, 8, 23, 3, 59),
        const LocalTime(4, 0),
      ),
      '2026-08-22',
    );
    expect(
      LogDayResolver.resolve(DateTime(2026, 8, 23, 4), const LocalTime(4, 0)),
      '2026-08-23',
    );
    expect(() => LogDayResolver.parseKey('2026-02-30'), throwsFormatException);
  });

  test('today does not prematurely break an active streak', () {
    final summaries = <DailySummary>[
      for (var day = 19; day <= 22; day++)
        DailySummary(
          logDayKey: '2026-08-$day',
          totalCountedMl: 2000,
          goalMlThatDay: 2000,
          goalMet: true,
        ),
      const DailySummary(
        logDayKey: '2026-08-23',
        totalCountedMl: 0,
        goalMlThatDay: 2000,
        goalMet: false,
      ),
    ];

    final result = StreakEngine.calculate(summaries, todayKey: '2026-08-23');
    expect(result.current, 4);
    expect(result.longest, 4);
    expect(
      StreakEngine.badges(result),
      containsAll(<MilestoneBadge>[
        MilestoneBadge.firstGoal,
        MilestoneBadge.threeDayStreak,
      ]),
    );
  });

  test('mascot mood has stable visual thresholds and overdue state', () {
    final now = DateTime(2026, 8, 23, 16);
    expect(MascotMoodResolver.resolve(progress: 0, now: now), MascotMood.empty);
    expect(
      MascotMoodResolver.resolve(progress: 1, now: now),
      MascotMood.celebrating,
    );
    expect(
      MascotMoodResolver.resolve(progress: 1.5, now: now),
      MascotMood.overflowing,
    );
    expect(
      MascotMoodResolver.resolve(
        progress: .4,
        now: now,
        lastDrinkAt: now.subtract(const Duration(hours: 4)),
      ),
      MascotMood.overdue,
    );
  });
}
