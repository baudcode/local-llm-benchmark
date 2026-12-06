import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/features/photos/photo_viewer_screen.dart';

Widget _viewerApp({required int initialIndex, int photoCount = 2}) {
  return MaterialApp(
    theme: ThemeData(useMaterial3: true),
    home: PhotoViewerScreen(
      photoUris: List<String>.generate(
        photoCount,
        (index) => '/missing/photo-$index.png',
      ),
      initialIndex: initialIndex,
    ),
  );
}

double _scaleOf(WidgetTester tester, {int page = 0}) {
  final viewer = tester.widget<InteractiveViewer>(
    find.byKey(ValueKey<String>('photo-viewer-page-$page')),
  );
  return viewer.transformationController!.value.getMaxScaleOnAxis();
}

void main() {
  testWidgets('opens on the requested photo and reports its position', (
    tester,
  ) async {
    await tester.pumpWidget(_viewerApp(initialIndex: 1));
    await tester.pumpAndSettle();

    expect(find.text('2 of 2'), findsOneWidget);
  });

  testWidgets('hides the counter for a single photo', (tester) async {
    await tester.pumpWidget(_viewerApp(initialIndex: 0, photoCount: 1));
    await tester.pumpAndSettle();

    expect(find.textContaining(' of '), findsNothing);
  });

  testWidgets('swipes to the next photo of the entry', (tester) async {
    await tester.pumpWidget(_viewerApp(initialIndex: 0));
    await tester.pumpAndSettle();
    expect(find.text('1 of 2'), findsOneWidget);

    await tester.fling(
      find.byKey(const ValueKey<String>('photo-viewer-gallery')),
      const Offset(-400, 0),
      1000,
    );
    await tester.pumpAndSettle();

    expect(find.text('2 of 2'), findsOneWidget);
  });

  testWidgets('double-tap zooms in and a second double-tap restores fit', (
    tester,
  ) async {
    await tester.pumpWidget(_viewerApp(initialIndex: 0));
    await tester.pumpAndSettle();
    expect(_scaleOf(tester), 1.0);

    final photo = find.byKey(const ValueKey<String>('photo-viewer-page-0'));
    await tester.tapAt(tester.getCenter(photo));
    await tester.pump(const Duration(milliseconds: 50));
    await tester.tapAt(tester.getCenter(photo));
    await tester.pumpAndSettle();

    expect(_scaleOf(tester), greaterThan(1.0));

    await tester.tapAt(tester.getCenter(photo));
    await tester.pump(const Duration(milliseconds: 50));
    await tester.tapAt(tester.getCenter(photo));
    await tester.pumpAndSettle();

    expect(_scaleOf(tester), 1.0);
  });

  testWidgets('a drag pans the photo instead of changing page while zoomed', (
    tester,
  ) async {
    await tester.pumpWidget(_viewerApp(initialIndex: 0));
    await tester.pumpAndSettle();

    final photo = find.byKey(const ValueKey<String>('photo-viewer-page-0'));
    await tester.tapAt(tester.getCenter(photo));
    await tester.pump(const Duration(milliseconds: 50));
    await tester.tapAt(tester.getCenter(photo));
    await tester.pumpAndSettle();
    expect(_scaleOf(tester), greaterThan(1.0));

    await tester.fling(
      find.byKey(const ValueKey<String>('photo-viewer-gallery')),
      const Offset(-400, 0),
      1000,
    );
    await tester.pumpAndSettle();

    expect(find.text('1 of 2'), findsOneWidget);
  });

  testWidgets('resets zoom when moving to another photo', (tester) async {
    await tester.pumpWidget(_viewerApp(initialIndex: 0));
    await tester.pumpAndSettle();

    final photo = find.byKey(const ValueKey<String>('photo-viewer-page-0'));
    await tester.tapAt(tester.getCenter(photo));
    await tester.pump(const Duration(milliseconds: 50));
    await tester.tapAt(tester.getCenter(photo));
    await tester.pumpAndSettle();
    expect(_scaleOf(tester), greaterThan(1.0));

    // Pinch back out so the gallery is scrollable again, then change page.
    await tester.tapAt(tester.getCenter(photo));
    await tester.pump(const Duration(milliseconds: 50));
    await tester.tapAt(tester.getCenter(photo));
    await tester.pumpAndSettle();

    await tester.fling(
      find.byKey(const ValueKey<String>('photo-viewer-gallery')),
      const Offset(-400, 0),
      1000,
    );
    await tester.pumpAndSettle();

    expect(find.text('2 of 2'), findsOneWidget);
    expect(_scaleOf(tester, page: 1), 1.0);
  });

  testWidgets('closes back to the previous screen', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: ThemeData(useMaterial3: true),
        home: Builder(
          builder: (context) => Scaffold(
            body: Center(
              child: ElevatedButton(
                key: const Key('openViewer'),
                onPressed: () => Navigator.of(context).push(
                  MaterialPageRoute<void>(
                    builder: (_) => const PhotoViewerScreen(
                      photoUris: <String>['/missing/photo-0.png'],
                      initialIndex: 0,
                    ),
                  ),
                ),
                child: const Text('open'),
              ),
            ),
          ),
        ),
      ),
    );

    await tester.tap(find.byKey(const Key('openViewer')));
    await tester.pumpAndSettle();
    expect(find.byType(PhotoViewerScreen), findsOneWidget);

    await tester.tap(find.byKey(const Key('closePhotoViewerButton')));
    await tester.pumpAndSettle();

    expect(find.byType(PhotoViewerScreen), findsNothing);
    expect(find.byKey(const Key('openViewer')), findsOneWidget);
  });
}
