import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:otterly/domain/domain.dart';

void main() {
  const codec = BackupCodec();

  BackupSnapshot fixture({bool remember = true}) {
    final settings = Settings.defaults().copyWith(
      setupComplete: true,
      mascot: MascotCharacter.axolotl,
      mascotMotion: MascotMotion.reduced,
      rememberedInputs: remember
          ? const CalculatorInputs(
              weightKg: 72,
              sex: SexOption.female,
              other: OtherFactor.pregnant,
            )
          : null,
    );
    const drink = Drink(
      id: 'water',
      name: 'Water',
      iconKey: 'drop',
      colorArgb: 0xff123456,
      volumeMl: 250,
    );
    final entry = IntakeEntry(
      id: 'entry',
      drinkId: drink.id,
      drinkNameAtLog: drink.name,
      colorArgbAtLog: drink.colorArgb,
      volumeMl: 250,
      hydrationFactorAtLog: 1,
      loggedAtUtc: DateTime.utc(2026, 8, 23, 10),
      loggedAtOffsetMinutes: 120,
      logDayKey: '2026-08-23',
      source: IntakeSource.app,
      clientDedupeKey: 'dedupe',
    );
    return BackupSnapshot(
      settings: settings,
      drinks: const <Drink>[drink],
      entries: <IntakeEntry>[entry],
      summaries: const <DailySummary>[
        DailySummary(
          logDayKey: '2026-08-23',
          totalCountedMl: 250,
          goalMlThatDay: 2000,
          goalMet: false,
          activityLevel: ActivityLevel.active,
        ),
      ],
      reminderSettings: ReminderSettings(),
      reminderLog: const <ReminderLogEntry>[],
    );
  }

  test('round-trips snapshots and isolates remembered calculator inputs', () {
    final encoded = codec.encode(fixture());
    final json = jsonDecode(encoded) as Map<String, Object?>;
    expect(json['calculatorInputs'], isA<Map<String, Object?>>());

    final decoded = codec.decode(encoded);
    expect(decoded.settings.mascot, MascotCharacter.axolotl);
    expect(decoded.settings.mascotMotion, MascotMotion.reduced);
    expect(decoded.settings.rememberedInputs?.weightKg, 72);
    expect(decoded.entries.single.countedMl, 250);
    expect(decoded.summaries.single.activityLevel, ActivityLevel.active);

    json.remove('calculatorInputs');
    final withoutBodyData = codec.decode(jsonEncode(json));
    expect(withoutBodyData.settings.rememberedInputs, isNull);
    expect(withoutBodyData.entries.single.id, 'entry');

    final summaries = json['dailySummaries']! as List<Object?>;
    (summaries.single as Map<String, Object?>).remove('activityLevel');
    expect(
      codec.decode(jsonEncode(json)).summaries.single.activityLevel,
      ActivityLevel.notVery,
    );
  });

  test('omits body fields when the user did not opt in', () {
    final json =
        jsonDecode(codec.encode(fixture(remember: false)))
            as Map<String, Object?>;
    expect(json.containsKey('calculatorInputs'), isFalse);
    expect(jsonEncode(json), isNot(contains('weightKg')));
  });

  test('rejects malformed or referentially invalid input', () {
    expect(
      () => codec.decode('{broken'),
      throwsA(isA<BackupFormatException>()),
    );
    final json = jsonDecode(codec.encode(fixture())) as Map<String, Object?>;
    (json['drinks']! as List<Object?>).clear();
    expect(
      () => codec.decode(jsonEncode(json)),
      throwsA(isA<BackupFormatException>()),
    );
  });
}
