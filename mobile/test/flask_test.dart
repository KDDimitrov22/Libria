import 'dart:convert';
import 'dart:io';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:libria/data/api.dart';

void main() {
  const python = String.fromEnvironment('TEST_PYTHON');
  test(
    'Dart client exchanges real requests with the Flask API',
    () async {
      FlutterSecureStorage.setMockInitialValues({});
      final server = await Process.start(python, ['tool/test_server.py']);
      addTearDown(() => server.kill());
      server.stderr.drain<void>();
      final port = await server.stdout
          .transform(utf8.decoder)
          .transform(const LineSplitter())
          .first
          .timeout(const Duration(seconds: 60));
      final api = Api(Uri.parse('http://127.0.0.1:$port/api/v1/'));
      await api.register(
        'reader',
        'reader@example.org',
        'example-test-password',
      );
      await api.signIn('reader@example.org', 'example-test-password');
      final restored = Api(Uri.parse('http://127.0.0.1:$port/api/v1/'));
      await restored.restore();
      expect(restored.signedIn, isTrue);
      final book = rows(
        (await api.books(
          search: 'Tolkien',
          scope: 'author',
          genre: 'fantasy',
        ))['books'],
      ).first;
      final id = book['id'];
      expect((await api.book(id))['title'], book['title']);
      await api.call('PUT', 'library/books/$id', data: {'status': 'read'});
      final journal = await api.call('GET', 'journal');
      expect(journal['level']['xp'], 100);
      final logged = await api.call(
        'POST',
        'journal/actions',
        data: {
          'action': 'pages',
          'book': id,
          'total': 200,
          'position': 25,
          'unit': 'percent',
        },
      );
      expect(logged['level']['xp'], 110);
      final bookJournal = await api.call(
        'GET',
        'journal',
        query: {'view': 'book', 'book': id},
      );
      expect(
        bookJournal['panels'][0]['lines'],
        contains('Current page: 50 of 200'),
      );
      await api.call('PUT', 'library/favorites/$id');
      await api.call('PUT', 'library/ratings/$id', data: {'score': 5});
      final shelves = await api.library();
      expect(rows(shelves['favorites']).single['id'], id);
      expect(
        rows(
          (await api.call('GET', 'library/history'))['history'],
        ).single['status'],
        'read',
      );
      for (final limit in [5, 10]) {
        final picks = rows((await api.picks(limit))['recommendations']);
        expect(picks.single['explanation'], isNotEmpty);
        expect(picks.single['book']['id'], isNot(id));
      }
      final choices = await api.call('GET', 'preferences/choices');
      final prefs = {
        'mode': 'content',
        'author_ids': [rows(choices['authors']).first['id']],
        'genre_ids': [rows(choices['genres']).first['id']],
      };
      expect(await api.call('PUT', 'preferences', data: prefs), prefs);
      const cover = String.fromEnvironment('TEST_COVER');
      if (cover.isNotEmpty) {
        final scan = (await api.scan(await File(cover).readAsBytes()))['scan'];
        final match = rows(
          scan['candidates'],
        ).firstWhere((b) => b['isbn'] == '0345272579');
        final confirmed = await api.call(
          'PUT',
          'recognitions/${scan['id']}/confirmation',
          data: {'book_id': match['id']},
        );
        expect(confirmed['scan']['confirmed'], isTrue);
      }
      await api.call('DELETE', 'library/favorites/$id');
      await api.call('DELETE', 'library/books/$id');
      await api.signOut();
      await expectLater(restored.library(), throwsA(isA<ApiFailure>()));
      expect(restored.signedIn, isFalse);
    },
    skip: python.isEmpty
        ? 'Set TEST_PYTHON to the Libria backend interpreter.'
        : false,
    timeout: const Timeout(Duration(minutes: 8)),
  );
}
