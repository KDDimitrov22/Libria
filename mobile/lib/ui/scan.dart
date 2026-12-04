import 'dart:ui' as ui;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';
import '../data/api.dart';
import 'common.dart';
import 'reader.dart';

/// Decode through the platform codec so iPhone HEIC photos reach Flask as PNG.
Future<Uint8List> coverPng(XFile file) async {
  final codec = await ui.instantiateImageCodec(await file.readAsBytes());
  try {
    final frame = await codec.getNextFrame();
    try {
      final encoded = await frame.image.toByteData(
        format: ui.ImageByteFormat.png,
      );
      if (encoded == null) throw ApiFailure('Choose another cover photograph.');
      return encoded.buffer.asUint8List();
    } finally {
      frame.image.dispose();
    }
  } finally {
    codec.dispose();
  }
}

Future<Uint8List?> selectCover(ImageSource source) async {
  final file = await ImagePicker().pickImage(
    source: source,
    maxWidth: 1600,
    maxHeight: 1600,
    imageQuality: 86,
    requestFullMetadata: false,
  );
  return file == null ? null : await coverPng(file);
}

class ScanPage extends StatefulWidget {
  final Api api;
  final Future<Uint8List?> Function(ImageSource) select;
  const ScanPage(this.api, {super.key, this.select = selectCover});
  @override
  State<ScanPage> createState() => _ScanPageState();
}

class _ScanPageState extends State<ScanPage> {
  Json? scan;
  Uint8List? bytes;
  String? message;
  bool busy = false;
  List<String> warnings = [];
  Future<void> pick(ImageSource source) async {
    setState(() {
      busy = true;
      message = null;
    });
    try {
      final png = await widget.select(source);
      if (png == null) return;
      if (png.length > 8 * 1024 * 1024) {
        throw ApiFailure(
          'This photo is too large. Crop the cover and try again.',
        );
      }
      if (mounted) {
        setState(() {
          bytes = png;
          scan = null;
          warnings = [];
        });
      }
    } on PlatformException catch (e) {
      if (mounted) {
        setState(
          () => message =
              e.code.contains('denied') || e.code.contains('restricted')
              ? 'Access is restricted. Allow access in iPhone Settings, or choose another photo source.'
              : 'The camera or photo library is unavailable. Try selecting a saved photo.',
        );
      }
    } on ApiFailure catch (error) {
      if (mounted) setState(() => message = error.message);
    } catch (e) {
      if (mounted) {
        setState(
          () => message = 'Could not open this photograph. Try a JPEG or PNG.',
        );
      }
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> submit() async {
    setState(() {
      busy = true;
      message = null;
    });
    try {
      final response = await widget.api.scan(bytes!);
      if (mounted) {
        setState(() {
          scan = response['scan'];
          warnings = List<String>.from(response['warnings']);
        });
      }
    } catch (e) {
      if (mounted) setState(() => message = e.toString());
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> confirm(int id) async {
    setState(() {
      busy = true;
      message = null;
    });
    try {
      final response = await widget.api.call(
        'PUT',
        'recognitions/${scan!['id']}/confirmation',
        data: {'book_id': id},
      );
      if (mounted) setState(() => scan = response['scan']);
    } catch (e) {
      if (mounted) setState(() => message = e.toString());
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => PageBody([
    const Heading('Scan a cover'),
    const Text(
      'Photograph the title and author in good light, or select a front cover from Photos.',
    ),
    const SizedBox(height: 12),
    FilledButton.icon(
      onPressed: busy ? null : () => pick(ImageSource.camera),
      icon: const Icon(Icons.photo_camera_outlined),
      label: const Text('Use camera'),
    ),
    OutlinedButton.icon(
      onPressed: busy ? null : () => pick(ImageSource.gallery),
      icon: const Icon(Icons.photo_library_outlined),
      label: const Text('Choose from Photos'),
    ),
    if (bytes != null) ...[
      Image.memory(bytes!, height: 170, semanticLabel: 'Selected book cover'),
      if (scan == null)
        FilledButton(
          onPressed: busy ? null : submit,
          child: const Text('Identify this cover'),
        ),
    ],
    if (busy)
      const LinearProgressIndicator(semanticsLabel: 'Processing photograph'),
    if (message != null) Text(message!),
    for (final text in warnings) Text(text),
    if (scan != null && scan!['confirmed'] == true) ...[
      const Heading('Edition confirmed'),
      FilledButton(
        onPressed: () =>
            openBook(context, widget.api, scan!['matched_book_id']),
        child: const Text('View book'),
      ),
    ] else if (scan != null) ...[
      const Heading('Possible editions'),
      if (rows(scan!['candidates']).isEmpty)
        const Text('No matching edition found. Try a clearer cover.'),
      for (final c in rows(scan!['candidates']))
        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  c['title'],
                  style: const TextStyle(fontFamily: 'Georgia', fontSize: 20),
                ),
                Text(
                  [
                    c['author'],
                    c['publisher'],
                    c['isbn'],
                  ].whereType<String>().where((s) => s.isNotEmpty).join(' · '),
                ),
                Text(
                  'Match score ${(c['score'] as num).toStringAsFixed(2)} · ${(c['evidence'] as List).join(', ')}',
                ),
                TextButton(
                  onPressed: busy ? null : () => confirm(c['id']),
                  child: const Text('Confirm edition'),
                ),
              ],
            ),
          ),
        ),
    ],
  ]);
}
