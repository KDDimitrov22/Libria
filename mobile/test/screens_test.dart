import 'dart:io';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:libria/data/api.dart';
import 'package:libria/main.dart';
import 'package:libria/ui/discover.dart';
import 'package:libria/ui/scan.dart';
import 'package:libria/ui/reader.dart';
import 'package:libria/ui/journal.dart';

void main() {
  late Api api;
  late List<RequestOptions> requests;
  final edition = {
    'id': 1,
    'title': 'The Hobbit',
    'authors': [
      {'id': 2, 'name': 'J. R. R. Tolkien'},
    ],
    'genres': <Json>[],
    'average_rating': 4.5,
    'rating_count': 2,
  };
  late Map<String, dynamic> shelves;
  late bool reject;
  setUp(() {
    FlutterSecureStorage.setMockInitialValues({});
    reject = false;
    shelves = {
      'read': <Json>[],
      'reading': <Json>[],
      'want_to_read': <Json>[],
      'favorites': <Json>[],
      'ratings': <Json>[],
    };
    requests = [];
    api = Api(backendUri('https://books.example/api/v1'));
    api.http.interceptors.add(
      InterceptorsWrapper(
        onRequest: (request, handler) {
          requests.add(request);
          if (reject) {
            handler.reject(
              DioException(
                requestOptions: request,
                response: Response(requestOptions: request, statusCode: 401),
              ),
            );
            return;
          }
          final path = request.path;
          final data = switch (path) {
            'auth/login' => {'access_token': 'test-device-token'},
            'auth/me' => {
              'user': {'username': 'reader', 'email': 'reader@example.org'},
            },
            'recommendations' => {
              'warning': null,
              'recommendations': [
                {'book': edition, 'explanation': 'A favourite author.'},
              ],
            },
            'library' => shelves,
            'books' => {
              'books': [edition],
              'page': 1,
              'total_pages': 1,
              'total': 1,
            },
            'books/1' => {'book': edition},
            'library/favorites/1' => null,
            'recognitions' => {
              'scan': {
                'id': 7,
                'confirmed': false,
                'candidates': [
                  {
                    'id': 1,
                    'title': 'The Hobbit',
                    'isbn': '0345272579',
                    'score': 0.9,
                    'evidence': ['title'],
                  },
                ],
              },
              'warnings': <String>[],
            },
            'recognitions/7/confirmation' => {
              'scan': {'id': 7, 'confirmed': true, 'matched_book_id': 1},
            },
            _ => throw StateError('Unexpected $path'),
          };
          if (path == 'library/favorites/1') shelves['favorites'] = [edition];
          handler.resolve(
            Response(
              requestOptions: request,
              statusCode: data == null ? 204 : 200,
              data: data,
            ),
          );
        },
      ),
    );
  });
  test('backend URL requires an explicit HTTPS API root', () {
    for (final value in [
      '',
      'http://books.test/api/v1',
      'https://user:pw@books.test/api/v1',
      'https://books.test/api',
      'https://books.test/api/v1?q=1',
    ]) {
      expect(() => backendUri(value), throwsA(isA<ApiFailure>()));
    }
    expect(backendUri('https://books.test/api/v1/').path, '/api/v1/');
  });
  test('restored credentials are cleared on a private 401', () async {
    await api.signIn('reader@example.org', 'secret');
    expect(requests.single.headers['Authorization'], isNull);
    await api.restore();
    expect(requests.last.headers['Authorization'], 'Bearer test-device-token');
    reject = true;
    await expectLater(api.library(), throwsA(isA<ApiFailure>()));
    expect(api.signedIn, false);
    expect(await api.storage.read(key: api.key), isNull);
  });
  testWidgets('onboarding leads to validated sign-in and the dashboard', (
    tester,
  ) async {
    await tester.pumpWidget(Libria(api));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Sign in'));
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(FilledButton, 'Sign in'));
    await tester.pumpAndSettle();
    expect(find.text('Enter your email address.'), findsOneWidget);
    await tester.enterText(
      find.byType(TextFormField).at(0),
      'reader@example.org',
    );
    await tester.enterText(find.byType(TextFormField).at(1), 'test-password');
    await tester.tap(find.widgetWithText(FilledButton, 'Sign in'));
    await tester.pumpAndSettle();
    expect(find.text('Your reading room'), findsOneWidget);
    expect(find.text('The Hobbit'), findsOneWidget);
  });
  testWidgets('journal form sends the chosen page and server-defined edition', (
    tester,
  ) async {
    Json? submitted;
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: JournalForm(
            {
              'label': 'Save progress',
              'fixed': {'book': 7, 'unit': 'page', 'total': 240},
              'fields': [
                {
                  'key': 'position',
                  'label': 'Current page',
                  'choices': [],
                  'value': '20',
                },
              ],
            },
            false,
            (values) => submitted = values,
          ),
        ),
      ),
    );
    await tester.enterText(find.byType(TextFormField), '50');
    await tester.tap(find.text('Save progress'));
    expect(submitted, {
      'book': 7,
      'unit': 'page',
      'total': 240,
      'position': '50',
    });
  });
  testWidgets('top-ten selection fetches backend explanations', (tester) async {
    await tester.pumpWidget(
      MaterialApp(home: Scaffold(body: Recommendations(api))),
    );
    await tester.pumpAndSettle();
    expect(requests.last.queryParameters['limit'], 5);
    await tester.tap(find.text('Top 10'));
    await tester.pumpAndSettle();
    expect(requests.last.queryParameters['limit'], 10);
    expect(find.textContaining('A favourite author.'), findsOneWidget);
  });
  testWidgets('saving a favourite reloads server shelf state', (tester) async {
    await tester.pumpWidget(
      MaterialApp(home: Scaffold(body: BookDetails(api, 1))),
    );
    await tester.pumpAndSettle();
    final fav = find.text('Add to favourites');
    await tester.ensureVisible(fav);
    await tester.tap(fav);
    await tester.pumpAndSettle();
    expect(find.text('Remove favourite'), findsOneWidget);
    expect(
      requests.where((r) => r.path == 'library/favorites/1').single.method,
      'PUT',
    );
  });
  testWidgets('scanner opens without requesting a photo', (tester) async {
    await tester.pumpWidget(MaterialApp(home: Scaffold(body: ScanPage(api))));
    await tester.pumpAndSettle();
    expect(find.text('Use camera'), findsOneWidget);
    expect(find.text('Choose from Photos'), findsOneWidget);
    expect(requests, isEmpty);
  });

  testWidgets('reader navigation fits a compact phone and an iPad', (
    tester,
  ) async {
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    tester.view.devicePixelRatio = 1;
    for (final size in [const Size(320, 568), const Size(1024, 768)]) {
      tester.view.physicalSize = size;
      await tester.pumpWidget(
        MaterialApp(home: HomeShell(api, key: ValueKey(size))),
      );
      await tester.pumpAndSettle();
      for (final name in ['Books', 'Scan', 'Library', 'Profile', 'Home']) {
        await tester.tap(
          find.descendant(
            of: find.byType(NavigationBar),
            matching: find.text(name),
          ),
        );
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);
      }
    }
  });

  testWidgets(
    'camera denial offers recovery and a cancelled selection sends no upload',
    (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: ScanPage(
              api,
              select: (source) async {
                if (source == ImageSource.camera) {
                  throw PlatformException(code: 'camera_access_denied');
                }
                return null;
              },
            ),
          ),
        ),
      );
      await tester.tap(find.text('Use camera'));
      await tester.pumpAndSettle();
      expect(find.textContaining('iPhone Settings'), findsOneWidget);
      await tester.tap(find.text('Choose from Photos'));
      await tester.pumpAndSettle();
      expect(find.text('Identify this cover'), findsNothing);
      expect(requests, isEmpty);
    },
  );

  testWidgets(
    'the reader previews, uploads and confirms a candidate explicitly',
    (tester) async {
      final png = File(
        'ios/Runner/Assets.xcassets/AppIcon.appiconset/Icon-App-60x60@2x.png',
      ).readAsBytesSync();
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(body: ScanPage(api, select: (_) async => png)),
        ),
      );
      await tester.tap(find.text('Choose from Photos'));
      await tester.pumpAndSettle();
      expect(requests, isEmpty);
      await tester.tap(find.text('Identify this cover'));
      await tester.pumpAndSettle();
      expect((requests.single.data as FormData).files.single.key, 'cover');
      final confirm = find.text('Confirm edition');
      await tester.ensureVisible(confirm);
      await tester.tap(confirm);
      await tester.pumpAndSettle();
      expect(find.text('Edition confirmed'), findsOneWidget);
      expect(requests.last.data, {'book_id': 1});
    },
  );
}
