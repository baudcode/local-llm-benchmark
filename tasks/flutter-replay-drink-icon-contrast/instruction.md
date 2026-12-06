# Change request for a Flutter app

`app.zip` holds the source of a Flutter app, with `pubspec.yaml` at the zip root. A user of the app sent the request below. The user wrote in German and drew marks on the screenshot by hand.

## Request (original wording)

> Entweder andere Farben oder das Icon muss dunkler (bei den Shortcuts ist es bereits so, am besten einheitlich) => [Image #1]

Attached screenshot: `image-1.png` (`[Image #1]` in the text).

## What to deliver

Change the app so that it does what the user asks. Write the complete changed project to `app_out.zip` in this folder, with the same layout as `app.zip`.

Rules:

- Keep the existing widget `Key` values and the public names of existing classes. Hidden tests use them.
- Do not add packages. The grader has no network access.
- `flutter analyze` must report no errors.
- Hidden widget tests check the requested behaviour, and that the other functions of the app still work.
- Flutter 3.35.6 is installed.

## Acceptance details

The request leaves design decisions open. The hidden tests check this point:

- In the list "My drinks" (`DrinksScreen`), the icon of each drink contrasts with the drink color: a dark icon on a light color and a light icon on a dark color. This applies to all stored colors, in the light theme and in the dark theme.
