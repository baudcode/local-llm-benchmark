import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:image/image.dart' as image;
import 'package:photo_journal/features/photos/journal_photo_compression.dart';

void main() {
  test('encodes RGBA crop pixels as a fixed-quality JPEG', () {
    const width = 960;
    const height = 720;
    final rgba = Uint8List(width * height * 4);
    for (var y = 0; y < height; y += 1) {
      for (var x = 0; x < width; x += 1) {
        final offset = (y * width + x) * 4;
        rgba[offset] = (x * 255 ~/ width);
        rgba[offset + 1] = (y * 255 ~/ height);
        rgba[offset + 2] = ((x + y) * 255 ~/ (width + height));
        rgba[offset + 3] = 255;
      }
    }

    final encoded = encodeJournalPhotoJpeg(
      JournalPhotoPixels(width: width, height: height, rgba: rgba),
    );
    final decoded = image.decodeJpg(encoded);

    expect(encoded[0], 0xff);
    expect(encoded[1], 0xd8);
    expect(decoded, isNotNull);
    expect(decoded!.width, width);
    expect(decoded.height, height);
  });
}
