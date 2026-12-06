import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:otterly/ui/ui.dart';

void main() {
  group('OtterlyTheme', () {
    test('provides complete light and dark Material 3 themes', () {
      expect(OtterlyTheme.light.useMaterial3, isTrue);
      expect(OtterlyTheme.light.brightness, Brightness.light);
      expect(OtterlyTheme.dark.useMaterial3, isTrue);
      expect(OtterlyTheme.dark.brightness, Brightness.dark);
      expect(OtterlyTheme.light.extension<HydrationColors>(), isNotNull);
      expect(OtterlyTheme.dark.extension<HydrationColors>(), isNotNull);
    });
  });

  group('mascot states', () {
    test('maps progress and overdue state to stable poses', () {
      expect(mascotPoseFor(progress: 0, overdue: false), MascotPose.resting);
      expect(mascotPoseFor(progress: .25, overdue: false), MascotPose.waking);
      expect(mascotPoseFor(progress: .5, overdue: false), MascotPose.paddling);
      expect(mascotPoseFor(progress: .75, overdue: false), MascotPose.proud);
      expect(
        mascotPoseFor(progress: 1, overdue: false),
        MascotPose.celebrating,
      );
      expect(mascotPoseFor(progress: 1.5, overdue: false), MascotPose.floating);
      expect(mascotPoseFor(progress: .4, overdue: true), MascotPose.overdue);
    });

    for (final style in MascotStyle.values) {
      testWidgets('paints ${style.name} in still mode', (tester) async {
        await tester.pumpWidget(
          _themed(
            AnimatedHydrationMascot(
              progress: 1,
              style: style,
              motionPreference: MotionPreference.off,
              semanticsLabel: '${style.name} progress companion',
            ),
          ),
        );
        await tester.pump();

        expect(
          find.byKey(const ValueKey('hydration_mascot_painter')),
          findsOneWidget,
        );
        expect(
          find.bySemanticsLabel('${style.name} progress companion'),
          findsOneWidget,
        );
        expect(tester.takeException(), isNull);
      });
    }

    testWidgets('platform reduced motion stops full ambient animation', (
      tester,
    ) async {
      await tester.pumpWidget(
        MaterialApp(
          theme: OtterlyTheme.light,
          home: MediaQuery(
            data: const MediaQueryData(disableAnimations: true),
            child: const Scaffold(
              body: AnimatedHydrationMascot(
                progress: .6,
                motionPreference: MotionPreference.full,
              ),
            ),
          ),
        ),
      );

      await tester.pumpAndSettle();
      expect(tester.hasRunningAnimations, isFalse);
    });
  });

  testWidgets('progress hero paints drink segments and exposes one value', (
    tester,
  ) async {
    const semantics = '1250 of 2000 millilitres, 62 percent';
    await tester.pumpWidget(
      _themed(
        const HydrationProgressHero(
          progress: .625,
          valueLabel: '1,250 ml',
          goalLabel: 'of 2,000 ml',
          semanticsLabel: semantics,
          motionPreference: MotionPreference.off,
          segments: [
            DrinkProgressSegment(fractionOfGoal: .4, color: Color(0xFF18A7AE)),
            DrinkProgressSegment(
              fractionOfGoal: .225,
              color: Color(0xFFE59354),
            ),
          ],
        ),
      ),
    );
    await tester.pump();

    expect(
      find.byKey(const ValueKey('hydration_progress_painter')),
      findsOneWidget,
    );
    expect(find.bySemanticsLabel(semantics), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('mascot and motion settings controls are selectable', (
    tester,
  ) async {
    var mascot = MascotStyle.otter;
    var motion = MotionPreference.full;
    await tester.pumpWidget(
      _themed(
        StatefulBuilder(
          builder: (context, setState) {
            return SizedBox(
              width: 360,
              child: SingleChildScrollView(
                child: Column(
                  children: [
                    MascotStylePicker(
                      selected: mascot,
                      motionPreference: MotionPreference.off,
                      onChanged: (value) => setState(() => mascot = value),
                      choices: const [
                        MascotChoice(style: MascotStyle.otter, label: 'Otter'),
                        MascotChoice(
                          style: MascotStyle.axolotl,
                          label: 'Axolotl',
                        ),
                        MascotChoice(
                          style: MascotStyle.capybara,
                          label: 'Capybara',
                        ),
                      ],
                    ),
                    MotionPreferencePicker(
                      selected: motion,
                      onChanged: (value) => setState(() => motion = value),
                      choices: const [
                        MotionChoice(
                          preference: MotionPreference.full,
                          label: 'Full',
                        ),
                        MotionChoice(
                          preference: MotionPreference.gentle,
                          label: 'Gentle',
                        ),
                        MotionChoice(
                          preference: MotionPreference.off,
                          label: 'Off',
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            );
          },
        ),
      ),
    );

    await tester.tap(find.bySemanticsLabel('Axolotl'));
    await tester.tap(find.text('Off'));
    await tester.pump();

    expect(mascot, MascotStyle.axolotl);
    expect(motion, MotionPreference.off);
    expect(tester.takeException(), isNull);
  });

  testWidgets('compact chart handles populated and empty data accessibly', (
    tester,
  ) async {
    await tester.pumpWidget(
      _themed(
        Column(
          children: [
            CompactHydrationChart(
              semanticsLabel: 'Weekly hydration chart, five of seven goals met',
              data: const [
                HydrationChartDatum(
                  value: 1800,
                  goal: 2000,
                  color: Color(0xFF18A7AE),
                  label: 'M',
                ),
                HydrationChartDatum(
                  value: 2300,
                  goal: 2000,
                  color: Color(0xFF4EAA79),
                  label: 'T',
                ),
              ],
            ),
            const CompactHydrationChart(
              height: 80,
              semanticsLabel: 'No hydration data yet',
              data: [],
            ),
          ],
        ),
      ),
    );
    await tester.pump();

    expect(
      find.byKey(const ValueKey('compact_hydration_chart_painter')),
      findsNWidgets(2),
    );
    expect(
      find.bySemanticsLabel('Weekly hydration chart, five of seven goals met'),
      findsOneWidget,
    );
    expect(find.bySemanticsLabel('No hydration data yet'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('reusable content survives 320dp width and 200 percent text', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(320, 640));
    addTearDown(() => tester.binding.setSurfaceSize(null));

    await tester.pumpWidget(
      MaterialApp(
        theme: OtterlyTheme.light,
        home: MediaQuery(
          data: const MediaQueryData(textScaler: TextScaler.linear(2)),
          child: Scaffold(
            body: SingleChildScrollView(
              child: HydrationEmptyState(
                title: 'Your first sip starts here',
                message:
                    'Add a drink and your gentle weekly picture will appear.',
                action: HydrationPrimaryButton(
                  expand: false,
                  label: 'Add a drink',
                  onPressed: _noop,
                ),
              ),
            ),
          ),
        ),
      ),
    );
    await tester.pump();

    expect(find.text('Your first sip starts here'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}

Widget _themed(Widget child) {
  return MaterialApp(
    theme: OtterlyTheme.light,
    darkTheme: OtterlyTheme.dark,
    home: Scaffold(body: Center(child: child)),
  );
}

void _noop() {}
