# Change request for a Flutter app

`app.zip` holds the source of a Flutter app, with `pubspec.yaml` at the zip root. A user of the app sent the request below. The app already has a 500 ml preset with the name "Large water".

## Request (original wording)

> Can we also add a large bottle (like 1L instead of 500ml).

## What to deliver

Change the app so that it does what the user asks. Write the complete changed project to `app_out.zip` in this folder, with the same layout as `app.zip`.

Rules:

- Keep the existing widget `Key` values and the public names of existing classes. Hidden tests use them.
- Do not add packages. The grader has no network access.
- `flutter analyze` must report no errors.
- Hidden widget tests check the requested behaviour, and that the other functions of the app still work.
- Flutter 3.35.6 is installed.

## Acceptance details

The hidden tests check this point:

- `AppDatabase.defaultDrinks` has a new preset with `volumeMl == 1000`. Keep the existing presets and their ids.
