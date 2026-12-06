# Change request for a Flutter app

`app.zip` holds the source of a Flutter app, with `pubspec.yaml` at the zip root. A user of the app sent the request below. The user wrote in German and drew marks on the screenshot by hand.

## Request (original wording)

> Fix: Wo kann man die Farbe für die Boobles ändern? Kann man evt. bei den "2" "25", "26" etc. einfügen?
> Text nur "New" dafür größere Schrift 
> "Diaries" oben auch größer bitte
> Sieht doof aus so viele Schriftgrößen gemischt [Image #1]

Attached screenshot: `image-1.png` (`[Image #1]` in the text).

## Follow-up request 1 (same session, original wording)

> Also add another circle with bearbeiten symbol to allow to set a custom color.

## What to deliver

Change the app so that it does what the user asks. Write the complete changed project to `app_out.zip` in this folder, with the same layout as `app.zip`.

Rules:

- Keep the existing widget `Key` values and the public names of existing classes. Hidden tests use them.
- Do not add packages. The grader has no network access.
- `flutter analyze` must report no errors.
- Hidden widget tests check the requested behaviour, and that the other functions of the app still work.
- Flutter 3.35.6 is installed.

## Interface that the hidden tests use

The request leaves design decisions open. The hidden tests need these names:

- In the Diaries screen, the color circle of a diary can be tapped. It has the key `ValueKey<String>('diary-color-<diary id>')`. A tap opens a dialog with the title `Diary color`.
- The dialog has one button for each color of this list. A test finds a button by its tooltip: `Purple` 0xFF806BFF, `Pink` 0xFFDB6D98, `Orange` 0xFFE58D45, `Yellow` 0xFFD4B54C, `Green` 0xFF519582, `Blue` 0xFF5285BD, `Lilac` 0xFFA878B5, `Brown` 0xFF8C7970. A tap sets `Diary.colorValue` to that value and closes the dialog. `Cancel` closes the dialog without a change. If the color of the diary is not in the list, the dialog also has a button with the tooltip `Current color`.
- The action menu of a diary (existing key `diary-actions-<diary id>`) has a new item `Change color` that opens the same dialog.
- A diary with a four-digit year as its name shows the last two digits in the circle (`2026` gives `26`). Other names show their first letter, as before.
- The button that creates a diary has the label `New`.
- Follow-up request: the color dialog has one more button with the tooltip `Custom color`. It opens a second dialog with a text field with the key `ValueKey<String>('custom-color-hex')`. The field accepts six hex digits, with or without `#`. A `FilledButton` with the text `Apply` is disabled while the input is not valid. `Apply` sets the color (alpha `FF`) and closes the two dialogs. `Cancel` in the second dialog goes back to the color dialog without a change.
- The color stays after the app loads its data again (`JournalController.flush()` and `initialize()`).
