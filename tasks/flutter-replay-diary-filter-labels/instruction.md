# Change request for a Flutter app

`app.zip` holds the source of a Flutter app, with `pubspec.yaml` at the zip root. A user of the app sent the request below. The user wrote in German and drew marks on the screenshot by hand.

## Request (original wording)

> Fix: Statt "All diaries" nur "All", Textgröße wie von den anderen auf der Seite 
> Die anderen gestrichenen Texte entfernen
> Bei dem "Eintrag hinzufügen"-Button nur das Symbol [Image #1]

Attached screenshot: `image-1.png` (`[Image #1]` in the text).

## What to deliver

Change the app so that it does what the user asks. Write the complete changed project to `app_out.zip` in this folder, with the same layout as `app.zip`.

Rules:

- Keep the existing widget `Key` values and the public names of existing classes. Hidden tests use them.
- Do not add packages. The grader has no network access.
- `flutter analyze` must report no errors.
- Hidden widget tests check the requested behaviour, and that the other functions of the app still work.
- Flutter 3.35.6 is installed.
