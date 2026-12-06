//! Hidden test: `hello_gui::draw` paints "Hello World" once, in the centre of the window.
//!
//! The test runs `draw` in a headless `egui::Context`. It opens no window.

use eframe::egui;

const TEXT: &str = "Hello World";
const TOLERANCE: f32 = 2.0;
const FRAMES: usize = 4;
const SIZES: [[f32; 2]; 3] = [[800.0, 600.0], [1280.0, 720.0], [1023.0, 437.0]];

/// One painted text that contains [`TEXT`].
struct Painted {
    /// The rectangle that the text layout occupies.
    layout: egui::Rect,
    /// The bounding box of the glyphs.
    ink: egui::Rect,
    /// The clip rectangle of the shape.
    clip: egui::Rect,
}

fn collect(shape: &egui::Shape, clip: egui::Rect, found: &mut Vec<Painted>) {
    match shape {
        egui::Shape::Vec(shapes) => {
            for nested in shapes {
                collect(nested, clip, found);
            }
        }
        egui::Shape::Text(text) if text.galley.text().contains(TEXT) => {
            found.push(Painted {
                layout: text.galley.rect.translate(text.pos.to_vec2()),
                ink: text.visual_bounding_rect(),
                clip,
            });
        }
        _ => {}
    }
}

/// Runs `draw` for some frames in a window of the given size. Returns the texts of the last frame.
fn paint(size: egui::Vec2) -> Vec<Painted> {
    let ctx = egui::Context::default();
    let mut found = Vec::new();
    for _ in 0..FRAMES {
        let input = egui::RawInput {
            screen_rect: Some(egui::Rect::from_min_size(egui::Pos2::ZERO, size)),
            ..Default::default()
        };
        let mut output = ctx.run_ui(input, |ui| hello_gui::draw(ui));
        found.clear();
        for clipped in &output.shapes {
            collect(&clipped.shape, clipped.clip_rect, &mut found);
        }
        output.textures_delta.clear();
    }
    found
}

fn near(a: egui::Pos2, b: egui::Pos2) -> bool {
    (a.x - b.x).abs() <= TOLERANCE && (a.y - b.y).abs() <= TOLERANCE
}

#[test]
fn hello_world_is_centred() {
    for [width, height] in SIZES {
        let size = egui::vec2(width, height);
        let centre = egui::pos2(width / 2.0, height / 2.0);
        let found = paint(size);
        assert_eq!(
            found.len(),
            1,
            "{width}x{height}: expected 1 painted text that contains {TEXT:?}, found {}",
            found.len()
        );
        let text = &found[0];
        println!(
            "{width}x{height}: layout centre {:?}, ink centre {:?}, window centre {centre:?}",
            text.layout.center(),
            text.ink.center()
        );
        assert!(
            text.clip.contains(text.ink.center()),
            "{width}x{height}: the text is outside its clip rectangle {:?}",
            text.clip
        );
        assert!(
            near(text.layout.center(), centre) || near(text.ink.center(), centre),
            "{width}x{height}: the text is not centred: layout centre {:?}, ink centre {:?}, window centre {centre:?}",
            text.layout.center(),
            text.ink.center()
        );
    }
}
