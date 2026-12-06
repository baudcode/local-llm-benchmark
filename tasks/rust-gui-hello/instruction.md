# Hello World desktop app with egui

Create a Rust desktop GUI application in this folder. The application opens one native window with the title `Hello World`. The window shows the text `Hello World` in its centre.

The folder is almost empty. Create the Cargo package yourself.

## Contract

1. **Package.** The work folder is the root of one Cargo package (`Cargo.toml` is in this folder). The package name is `hello-gui`. The package has:
   - a library target in `src/lib.rs` (crate name `hello_gui`);
   - a binary target in `src/main.rs` (binary name `hello-gui`).
2. **Framework.** Use `eframe` version 0.37 (for example `eframe = "0.37"`; the current release is 0.37.0). Do not use a different minor version. `eframe` exports `egui` as `eframe::egui`.
3. **Library.** The library has this public function:

   ```rust
   pub fn draw(ui: &mut eframe::egui::Ui)
   ```

   `draw` draws the complete user interface of the window. Its argument is the root `Ui` of the window: the `Ui` that `eframe` gives to the application in each frame (`eframe::App::ui`), which covers the full content area of the window. `draw` needs no other state.
4. **Text.** `draw` paints the text `Hello World` exactly one time, as one piece of text. The centre of the text is the centre of the window, horizontally and vertically, with a tolerance of 2 points. This must be true for each window size, and the text must stay in the centre when the user changes the size of the window. Font, text size and colours are your decision.
5. **Binary.** `main` opens one native window with the title `Hello World`. In each frame it calls `hello_gui::draw` with the root `Ui`. All drawing is in `draw`.
6. **Build.** `cargo build --release` must succeed (Rust 1.98) and must make the binary `target/release/hello-gui`.

## How the result is graded

The grader builds the package with `cargo build --release`. Then it checks what `hello_gui::draw` paints. It does not open a window.

## Notes

- `cargo` is in `~/.cargo/bin`. If the shell does not find it, run `export PATH="$HOME/.cargo/bin:$PATH"`.
- If you start the binary, it opens a real window and does not exit until that window is closed. Do not wait for it without a time limit.
