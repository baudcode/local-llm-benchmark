import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:otterly/domain/domain.dart';
import 'package:otterly/features/drinks/drinks_screen.dart';
import 'package:otterly/l10n/generated/app_localizations.dart';
import 'package:otterly/ui/theme/otterly_theme.dart';

const _lightColor = 0xFFA5D6A7;
const _darkColor = 0xFF4E342E;

Widget _app(ThemeData theme) => MaterialApp(
  theme: theme,
  localizationsDelegates: AppLocalizations.localizationsDelegates,
  supportedLocales: AppLocalizations.supportedLocales,
  home: DrinksScreen(
    settings: Settings.defaults(),
    drinks: const <Drink>[
      Drink(
        id: 'bench-light',
        name: 'Light drink',
        iconKey: 'tea',
        colorArgb: _lightColor,
        volumeMl: 250,
        sortOrder: 0,
        isPinned: true,
      ),
      Drink(
        id: 'bench-dark',
        name: 'Dark drink',
        iconKey: 'coffee',
        colorArgb: _darkColor,
        volumeMl: 200,
        sortOrder: 1,
        isPinned: true,
      ),
    ],
    onSave: (_) async {},
    onReorder: (_) async {},
  ),
);

Brightness _iconBrightness(WidgetTester tester, String id, IconData data) {
  final finder = find.descendant(
    of: find.byKey(Key('drink_$id')),
    matching: find.byIcon(data),
  );
  expect(finder, findsOneWidget);
  final icon = tester.widget<Icon>(finder);
  final color = icon.color ?? IconTheme.of(tester.element(finder)).color!;
  return ThemeData.estimateBrightnessForColor(color);
}

void main() {
  for (final entry in <String, ThemeData>{
    'light': OtterlyTheme.light,
    'dark': OtterlyTheme.dark,
  }.entries) {
    testWidgets('drink icons contrast with the drink color, ${entry.key} theme', (
      tester,
    ) async {
      await tester.pumpWidget(_app(entry.value));
      await tester.pumpAndSettle();

      expect(
        _iconBrightness(
          tester,
          'bench-light',
          Icons.emoji_food_beverage_rounded,
        ),
        Brightness.dark,
        reason: 'a light drink color needs a dark icon',
      );
      expect(
        _iconBrightness(tester, 'bench-dark', Icons.coffee_rounded),
        Brightness.light,
        reason: 'a dark drink color needs a light icon',
      );
    });
  }
}
