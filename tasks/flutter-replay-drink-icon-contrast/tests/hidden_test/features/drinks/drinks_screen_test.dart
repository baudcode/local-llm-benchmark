import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:otterly/data/data.dart';
import 'package:otterly/domain/domain.dart';
import 'package:otterly/features/drinks/drinks_screen.dart';
import 'package:otterly/l10n/generated/app_localizations.dart';
import 'package:otterly/ui/theme/otterly_theme.dart';

void main() {
  for (final iconKey in ['glass_small', 'glass_large', 'smoothie']) {
    testWidgets('saves and displays $iconKey', (tester) async {
      Drink? saved;
      await tester.pumpWidget(
        _app(
          DrinksScreen(
            settings: Settings.defaults(),
            drinks: const [],
            onSave: (drink) async => saved = drink,
            onReorder: (_) async {},
          ),
        ),
      );
      await tester.tap(find.byKey(const Key('new_drink')));
      await tester.pumpAndSettle();
      await tester.enterText(find.byKey(const Key('drink_name')), 'My drink');
      await tester.tap(find.byKey(ValueKey('drink_icon_$iconKey')));
      await tester.ensureVisible(find.byKey(const Key('drink_save')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('drink_save')));
      await tester.pumpAndSettle();
      expect(saved?.iconKey, iconKey);
      expect(
        find.byIcon(
          iconKey == 'smoothie'
              ? Icons.blender_rounded
              : Icons.local_drink_rounded,
        ),
        findsOneWidget,
      );
      if (iconKey.startsWith('glass')) {
        final icon = tester.widget<Icon>(
          find.byIcon(Icons.local_drink_rounded),
        );
        expect(icon.size, iconKey == 'glass_small' ? 24 * .72 : 24);
      }
    });
  }

  test('large water preset uses the water icon', () {
    final largeWater = AppDatabase.defaultDrinks.singleWhere(
      (drink) => drink.id == 'water-500',
    );

    expect(largeWater.iconKey, 'water_drop');
  });

  testWidgets('offers seven drink colors', (tester) async {
    await tester.pumpWidget(
      _app(
        DrinksScreen(
          settings: Settings.defaults(),
          drinks: const [],
          onSave: (_) async {},
          onReorder: (_) async {},
        ),
      ),
    );

    await tester.tap(find.byKey(const Key('new_drink')));
    await tester.pumpAndSettle();

    for (final color in const [
      0xFF74D7E4,
      0xFF80CBC4,
      0xFFFFCC80,
      0xFFCE93D8,
      0xFFA5D6A7,
      0xFFFFAB91,
      0xFF90CAF9,
    ]) {
      expect(find.byKey(ValueKey('drink_color_$color')), findsOneWidget);
    }
  });

  testWidgets('opens the drink form from a drink edit button', (tester) async {
    const drink = Drink(
      id: 'water',
      name: 'Water',
      iconKey: 'water',
      colorArgb: 0xFF74D7E4,
      volumeMl: 250,
    );

    await tester.pumpWidget(
      _app(
        DrinksScreen(
          settings: Settings.defaults(),
          drinks: const [drink],
          onSave: (_) async {},
          onReorder: (_) async {},
        ),
      ),
    );
    await tester.pump();

    expect(find.byKey(const Key('edit_drink_water')), findsOneWidget);
    await tester.tap(find.byKey(const Key('edit_drink_water')));
    await tester.pumpAndSettle();

    expect(find.text('Edit drink'), findsOneWidget);
    expect(find.byKey(const Key('drink_name')), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}

Widget _app(Widget home) => MaterialApp(
  theme: OtterlyTheme.light,
  localizationsDelegates: AppLocalizations.localizationsDelegates,
  supportedLocales: AppLocalizations.supportedLocales,
  home: home,
);
