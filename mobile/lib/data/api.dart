import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

typedef Json = Map<String, dynamic>;
List<Json> rows(dynamic value) => (value as List).cast<Json>();

class ApiFailure implements Exception {
  final String message;
  ApiFailure(this.message);
  @override
  String toString() => message;
}

Uri backendUri(String value) {
  final uri = Uri.tryParse(value);
  if (uri == null ||
      uri.scheme != 'https' ||
      uri.host.isEmpty ||
      uri.userInfo.isNotEmpty ||
      uri.hasQuery ||
      uri.hasFragment ||
      uri.path.replaceFirst(RegExp(r'/$'), '') != '/api/v1') {
    throw ApiFailure(
      'Set LIBRIA_API_URL to the HTTPS address of your Libria server, ending in /api/v1.',
    );
  }
  return uri.replace(path: '/api/v1/');
}

class Api extends ChangeNotifier {
  final Dio http;
  final FlutterSecureStorage storage;
  final String key;
  String? _token;
  bool expired = false;
  bool get signedIn => _token != null;

  Api(Uri base, {Dio? transport, this.storage = const FlutterSecureStorage()})
    : key = 'libria.token.${base.toString()}',
      http = transport ?? Dio() {
    http.options = BaseOptions(
      baseUrl: base.toString(),
      followRedirects: false,
      connectTimeout: const Duration(seconds: 15),
      receiveTimeout: const Duration(seconds: 40),
    );
  }

  Future<void> restore() async {
    _token = await storage.read(key: key);
    if (_token != null) {
      await call('GET', 'auth/me');
    }
  }

  Future<Json> call(
    String method,
    String path, {
    Object? data,
    Json? query,
    bool private = true,
  }) async {
    final token = private ? _token : null;
    try {
      final result = await http.request<dynamic>(
        path,
        data: data,
        queryParameters: query,
        options: Options(
          method: method,
          headers: {if (token != null) 'Authorization': 'Bearer $token'},
          receiveTimeout: path == 'recognitions'
              ? const Duration(minutes: 5)
              : null,
        ),
      );
      if (result.statusCode == 204) {
        final level = result.headers.value('X-Libria-Level-Up');
        return {'level_up': ?level};
      }
      if (result.data is! Json) {
        throw ApiFailure('The server returned an unreadable response.');
      }
      return result.data as Json;
    } on DioException catch (error) {
      if (error.response?.statusCode == 401 &&
          token != null &&
          _token == token) {
        expired = true;
        await _forget();
        throw ApiFailure('Your session expired. Please sign in again.');
      }
      final response = error.response?.data;
      if (response is Map &&
          response['error'] is Map &&
          response['error']['message'] is String) {
        throw ApiFailure(response['error']['message']);
      }
      throw ApiFailure(
        error.response == null
            ? 'Could not reach Libria. Check your connection and try again.'
            : 'Libria returned HTTP ${error.response?.statusCode}. Please try again.',
      );
    }
  }

  Future<void> signIn(String email, String password) async {
    final response = await call(
      'POST',
      'auth/login',
      private: false,
      data: {'email': email, 'password': password},
    );
    final value = response['access_token'] as String;
    await storage.write(key: key, value: value);
    _token = value;
    expired = false;
    notifyListeners();
  }

  Future<void> register(String username, String email, String password) async {
    await call(
      'POST',
      'auth/register',
      private: false,
      data: {'username': username, 'email': email, 'password': password},
    );
  }

  Future<void> _forget() async {
    _token = null;
    try {
      await storage.delete(key: key);
    } finally {
      notifyListeners();
    }
  }

  Future<void> signOut() async {
    await call('POST', 'auth/logout');
    expired = false;
    await _forget();
  }

  Future<Json> books({
    String search = '',
    String genre = '',
    String scope = 'all',
    String sort = 'popularity',
    int page = 1,
  }) => call(
    'GET',
    'books',
    query: {
      'q': search,
      'genre': genre,
      'scope': scope,
      'sort': sort,
      'page': page,
      'per_page': 12,
    },
  );
  Future<Json> picks(int limit) =>
      call('GET', 'recommendations', query: {'limit': limit});
  Future<Json> library() => call('GET', 'library');
  Future<Json> book(int id) async =>
      (await call('GET', 'books/$id'))['book'] as Json;
  Future<Json> scan(Uint8List bytes) async {
    final photo = MultipartFile.fromBytes(
      bytes,
      filename: 'cover.png',
      contentType: DioMediaType('image', 'png'),
    );
    if (photo.length > 8 * 1024 * 1024) {
      throw ApiFailure('Choose a photograph smaller than 8 MiB.');
    }
    return call(
      'POST',
      'recognitions',
      data: FormData.fromMap({'cover': photo}),
    );
  }
}
