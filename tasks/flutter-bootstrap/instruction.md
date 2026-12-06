# Create a Flutter app

This folder is empty. Create a new Flutter app here, with `pubspec.yaml` at the root of this folder (not in a subfolder).

## Requirements

- The package name is `bench_app`.
- The app supports the `web` platform.
- `lib/main.dart` defines a widget class `BenchApp` with a `const` constructor without arguments, and a `main()` function that runs `const BenchApp()`.
- The home screen shows an app bar with the title `Bench`.
- The home screen shows the text `Count: 0`.
- A floating action button with the key `Key('increment')` adds 1 to the count. After one tap, the screen shows `Count: 1`.

## Checks

The grader runs these steps in this folder:

1. `flutter pub get --offline`
2. `flutter analyze` (no errors)
3. A hidden widget test that starts `BenchApp` and checks the points above.
4. `flutter build web` (must succeed).

## Environment

- Flutter 3.35.6 is installed and on the `PATH`.
- There is no network access for packages. Use `flutter create --offline`, and use only packages that come with the Flutter SDK.
