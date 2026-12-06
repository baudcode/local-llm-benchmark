#!/usr/bin/env bash
# Oracle: apply.sh <workdir> writes the reference package.
set -euo pipefail

WORK="$1"
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$WORK/src"
cp "$HERE/Cargo.lock" "$WORK/Cargo.lock"

cat > "$WORK/Cargo.toml" <<'TOML'
[package]
name = "hello-gui"
version = "0.1.0"
edition = "2024"

[dependencies]
eframe = { version = "0.37", default-features = false, features = ["default_fonts", "glow", "x11", "wayland"] }
TOML

cat > "$WORK/src/lib.rs" <<'RUST'
use eframe::egui;

/// Draws the complete user interface: the text "Hello World" in the centre of the given area.
pub fn draw(ui: &mut egui::Ui) {
    egui::CentralPanel::default().show(ui, |ui| {
        ui.centered_and_justified(|ui| {
            ui.heading("Hello World");
        });
    });
}
RUST

cat > "$WORK/src/main.rs" <<'RUST'
use eframe::egui;

fn main() -> eframe::Result {
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_title("Hello World")
            .with_inner_size([800.0, 600.0]),
        ..Default::default()
    };
    eframe::run_ui_native("Hello World", options, |ui, _frame| hello_gui::draw(ui))
}
RUST
