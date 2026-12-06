import 'package:flutter_test/flutter_test.dart';
import 'package:otterly/domain/domain.dart';

void main() {
  group('ReminderPlanner', () {
    test('generates the interval grid inside the waking window', () {
      final now = DateTime(2026, 8, 23, 6);
      final reminders = ReminderPlanner.plan(
        settings: ReminderSettings(
          mode: ReminderMode.interval,
          intervalMinutes: 90,
        ),
        now: now,
        horizon: const Duration(hours: 17),
      );

      expect(
        reminders.map(
          (item) => '${item.scheduledFor.hour}:${item.scheduledFor.minute}',
        ),
        <String>[
          '7:0',
          '8:30',
          '10:0',
          '11:30',
          '13:0',
          '14:30',
          '16:0',
          '17:30',
          '19:0',
          '20:30',
          '22:0',
        ],
      );
      expect(
        reminders.every(
          (item) =>
              item.scheduleMode == ReminderScheduleMode.inexactAllowWhileIdle,
        ),
        isTrue,
      );
    });

    test('wraps a cross-midnight interval without duplicate slots', () {
      final reminders = ReminderPlanner.plan(
        settings: ReminderSettings(
          mode: ReminderMode.interval,
          intervalMinutes: 120,
          wakeTime: const LocalTime(22, 0),
          bedTime: const LocalTime(6, 0),
        ),
        now: DateTime(2026, 8, 23, 21),
        horizon: const Duration(hours: 10),
      );

      expect(reminders.map((item) => item.scheduledFor.hour), <int>[
        22,
        0,
        2,
        4,
      ]);
      expect(reminders.map((item) => item.id).toSet().length, reminders.length);
    });

    test('clips custom times and respects goal completion', () {
      final settings = ReminderSettings(
        mode: ReminderMode.custom,
        customTimes: const <LocalTime>[
          LocalTime(2, 0),
          LocalTime(8, 0),
          LocalTime(12, 30),
          LocalTime(18, 45),
        ],
      );
      final reminders = ReminderPlanner.plan(
        settings: settings,
        now: DateTime(2026, 8, 23, 6),
        horizon: const Duration(hours: 17),
        exactAlarmAvailable: true,
      );
      expect(reminders.map((item) => item.scheduledFor.hour), <int>[8, 12, 18]);
      expect(
        reminders.every(
          (item) =>
              item.scheduleMode == ReminderScheduleMode.exactAllowWhileIdle,
        ),
        isTrue,
      );
      expect(
        ReminderPlanner.plan(
          settings: settings,
          now: DateTime(2026, 8, 23, 6),
          goalMetToday: true,
          horizon: const Duration(hours: 17),
        ),
        isEmpty,
      );

      final rolling = ReminderPlanner.plan(
        settings: settings,
        now: DateTime(2026, 8, 23, 6),
        goalMetToday: true,
      );
      expect(rolling.every((item) => item.scheduledFor.day != 23), isTrue);
      expect(rolling, isNotEmpty, reason: 'Tomorrow remains scheduled.');
    });
  });
}
