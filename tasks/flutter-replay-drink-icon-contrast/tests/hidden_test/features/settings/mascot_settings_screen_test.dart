import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:otterly/domain/domain.dart';
import 'package:otterly/features/settings/mascot_settings_screen.dart';
import 'package:otterly/l10n/generated/app_localizations.dart';
import 'package:otterly/ui/theme/otterly_theme.dart';

void main() {
  testWidgets('changes character and motion through callback-driven preview', (
    tester,
  ) async {
    var character = MascotCharacter.otter;
    var motion = MascotMotion.full;

    await tester.pumpWidget(
      _app(
        StatefulBuilder(
          builder: (context, setState) {
            return MascotSettingsScreen(
              selectedCharacter: character,
              selectedMotion: motion,
              onCharacterChanged: (value) {
                setState(() => character = value);
              },
              onMotionChanged: (value) {
                setState(() => motion = value);
              },
            );
          },
        ),
      ),
    );
    await tester.pump();

    expect(find.byKey(const Key('mascot_live_preview')), findsOneWidget);
    await tester.tap(find.bySemanticsLabel('Axolotl'));
    await tester.pump();
    expect(character, MascotCharacter.axolotl);
    expect(find.bySemanticsLabel('Axolotl, Motion: Full'), findsOneWidget);

    await tester.drag(find.byType(ListView), const Offset(0, -500));
    await tester.pump();
    await tester.tap(find.text('Off'));
    await tester.pump();
    expect(motion, MascotMotion.off);
    expect(find.bySemanticsLabel('Axolotl, Motion: Off'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}

Widget _app(Widget home) => MaterialApp(
  theme: OtterlyTheme.light,
  localizationsDelegates: AppLocalizations.localizationsDelegates,
  supportedLocales: AppLocalizations.supportedLocales,
  home: home,
);
