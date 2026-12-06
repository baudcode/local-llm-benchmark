import 'package:flutter_test/flutter_test.dart';
import 'package:otterly/domain/domain.dart';

void main() {
  group('GoalCalculator', () {
    test('matches the specification formula and rounding', () {
      final cases = <(CalculatorInputs, int, int)>[
        (
          const CalculatorInputs(
            weightKg: 65,
            activity: ActivityLevel.somewhat,
          ),
          2395,
          2400,
        ),
        (
          const CalculatorInputs(weightKg: 65, sex: SexOption.female),
          2015,
          2000,
        ),
        (
          const CalculatorInputs(
            weightKg: 90,
            sex: SexOption.male,
            activity: ActivityLevel.veryActive,
            climate: Climate.hot,
          ),
          4400,
          4000,
        ),
        (
          const CalculatorInputs(
            weightKg: 60,
            sex: SexOption.female,
            activity: ActivityLevel.somewhat,
            climate: Climate.warm,
            other: OtherFactor.breastfeeding,
          ),
          3060,
          3050,
        ),
        (const CalculatorInputs(weightKg: 25), 825, 1000),
      ];

      for (final item in cases) {
        final estimate = GoalCalculator.estimate(item.$1);
        expect(estimate.preClampMl, item.$2);
        expect(estimate.goalMl, item.$3);
        expect(
          estimate.breakdown.fold<int>(0, (sum, row) => sum + row.deltaMl),
          estimate.preClampMl,
        );
      }
    });

    test('marks only safety-rail clamps and high goals', () {
      final ordinary = GoalCalculator.estimate(
        const CalculatorInputs(weightKg: 65),
      );
      final high = GoalCalculator.estimate(
        const CalculatorInputs(
          weightKg: 90,
          sex: SexOption.male,
          activity: ActivityLevel.veryActive,
          climate: Climate.hot,
        ),
      );

      expect(ordinary.clamped, isFalse);
      expect(ordinary.showHighIntakeNote, isFalse);
      expect(high.clamped, isTrue);
      expect(high.showHighIntakeNote, isTrue);
    });

    test('rejects invalid weight and clamps manual goals', () {
      expect(
        () => GoalCalculator.estimate(const CalculatorInputs(weightKg: 5)),
        throwsA(isA<GoalCalculationException>()),
      );
      expect(
        () => GoalCalculator.estimate(const CalculatorInputs(weightKg: 251)),
        throwsA(isA<GoalCalculationException>()),
      );
      expect(GoalCalculator.sanitizeManualGoal(50), 1000);
      expect(GoalCalculator.sanitizeManualGoal(2326), 2350);
      expect(GoalCalculator.sanitizeManualGoal(9000), 4000);
    });
  });

  group('Units and hydration', () {
    test('keeps canonical ml stable across display conversions', () {
      expect(
        Units.displayVolume(250, VolumeUnit.flOzUS),
        closeTo(8.4535, .001),
      );
      expect(
        Units.canonicalVolume(
          Units.displayVolume(250, VolumeUnit.flOzUS),
          VolumeUnit.flOzUS,
        ),
        250,
      );
      expect(Units.poundsToKilograms(160), closeTo(72.5748, .001));
    });

    test('rounds each hydration snapshot independently', () {
      expect(HydrationMath.countedMl(200, .7), 140);
      expect(HydrationMath.remaining(countedMl: 2600, goalMl: 2000), 0);
      expect(() => HydrationMath.countedMl(200, 1.1), throwsArgumentError);
    });
  });
}
