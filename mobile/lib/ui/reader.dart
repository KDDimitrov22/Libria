import 'package:flutter/material.dart';
import '../data/api.dart';
import 'common.dart';
import 'journal.dart';

const shelfNames = {
  'want_to_read': 'To read',
  'reading': 'Currently reading',
  'paused': 'Paused',
  'abandoned': 'Abandoned',
  'read': 'Completed',
  'favorites': 'Favourites',
};

Future<void> openBook(BuildContext context, Api api, int id) =>
    openPage(context, 'Book details', BookDetails(api, id));

class BookDetails extends StatefulWidget {
  final Api api;
  final int id;
  const BookDetails(this.api, this.id, {super.key});
  @override
  State<BookDetails> createState() => _BookDetailsState();
}

class _BookDetailsState extends State<BookDetails> {
  bool busy = false;
  Future<void> update(
    String method,
    String path,
    Json? data,
    VoidCallback reload,
  ) async {
    setState(() => busy = true);
    try {
      final result = await widget.api.call(
        method,
        'library/$path/${widget.id}',
        data: data,
      );
      if (mounted) {
        if (result['level_up'] != null) {
          notice(
            context,
            "Congratulations on reaching level ${result['level_up']}!",
          );
        }
        reload();
      }
    } catch (e) {
      if (mounted) notice(context, e);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => PageBody([
    Load(
      () async => {
        'book': await widget.api.book(widget.id),
        'shelves': await widget.api.library(),
      },
      (data, reload) {
        final book = data['book'] as Json, shelves = data['shelves'] as Json;
        bool contains(String key) =>
            rows(shelves[key] ?? []).any((b) => b['id'] == widget.id);
        final status =
            [
              'want_to_read',
              'reading',
              'read',
              'paused',
              'abandoned',
            ].where(contains).firstOrNull ??
            '';
        final favorite = contains('favorites');
        final score =
            rows(
                  shelves['ratings'],
                ).where((r) => r['book_id'] == widget.id).firstOrNull?['score']
                as int?;
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Center(
              child: SizedBox(width: 112, height: 164, child: Jacket(book)),
            ),
            Heading(book['title']),
            Text(rows(book['authors']).map((a) => a['name']).join(', ')),
            Text(
              rows(book['genres']).map((g) => g['name']).join(' · '),
              style: const TextStyle(color: gold),
            ),
            const SizedBox(height: 12),
            Text(
              book['description'] ??
                  'No description available for this edition.',
            ),
            if (book['isbn'] != null) Text('ISBN ${book['isbn']}'),
            Text(
              '${(book['average_rating'] as num).toStringAsFixed(1)} / 5 · ${book['rating_count']} ratings',
            ),
            const Heading('My shelf'),
            TextButton(
              onPressed: () async {
                await openPage(
                  context,
                  'Book journal',
                  ReadingJournal(widget.api, book: widget.id),
                );
                if (mounted) reload();
              },
              child: const Text('Log pages, review or share'),
            ),
            DropdownButtonFormField<String>(
              initialValue: status,
              decoration: const InputDecoration(labelText: 'Reading status'),
              items: [
                const DropdownMenuItem(value: '', child: Text('Off shelf')),
                for (final s in shelfNames.keys.where((s) => s != 'favorites'))
                  DropdownMenuItem(value: s, child: Text(shelfNames[s]!)),
              ],
              onChanged: busy
                  ? null
                  : (s) {
                      if (s != null) {
                        update(
                          s.isEmpty ? 'DELETE' : 'PUT',
                          'books',
                          s.isEmpty ? null : {'status': s},
                          reload,
                        );
                      }
                    },
            ),
            const SizedBox(height: 10),
            OutlinedButton.icon(
              onPressed: busy
                  ? null
                  : () => update(
                      favorite ? 'DELETE' : 'PUT',
                      'favorites',
                      null,
                      reload,
                    ),
              icon: Icon(favorite ? Icons.favorite : Icons.favorite_border),
              label: Text(favorite ? 'Remove favourite' : 'Add to favourites'),
            ),
            const Heading('My rating'),
            Wrap(
              spacing: 4,
              children: [
                for (var i = 1; i <= 5; i++)
                  ChoiceChip(
                    label: Text('$i ★'),
                    selected: score == i,
                    onSelected: busy
                        ? null
                        : (_) => update('PUT', 'ratings', {'score': i}, reload),
                  ),
              ],
            ),
            if (busy) const LinearProgressIndicator(),
          ],
        );
      },
    ),
  ]);
}

class LibraryPage extends StatefulWidget {
  final Api api;
  const LibraryPage(this.api, {super.key});
  @override
  State<LibraryPage> createState() => _LibraryPageState();
}

class _LibraryPageState extends State<LibraryPage> {
  String section = 'reading';
  @override
  Widget build(BuildContext context) => PageBody([
    Load(
      widget.api.library,
      (data, reload) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Wrap(
            spacing: 6,
            children: [
              for (final s in shelfNames.entries)
                ChoiceChip(
                  label: Text(s.value),
                  selected: section == s.key,
                  onSelected: (_) => setState(() => section = s.key),
                ),
            ],
          ),
          Heading(shelfNames[section]!),
          if (rows(data[section]).isEmpty)
            const Text('No books on this shelf yet.'),
          for (final b in rows(data[section]))
            BookTile(b, () async {
              await openBook(context, widget.api, b['id']);
              if (mounted) reload();
            }),
          const Divider(),
          ListTile(
            leading: const Icon(Icons.history),
            title: const Text('Reading history'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () async {
              await openPage(
                context,
                'Reading history',
                HistoryPage(widget.api),
              );
              if (mounted) reload();
            },
          ),
        ],
      ),
    ),
  ]);
}

class HistoryPage extends StatelessWidget {
  final Api api;
  const HistoryPage(this.api, {super.key});
  @override
  Widget build(BuildContext context) => PageBody([
    Load(
      () async => {
        'history': (await api.call('GET', 'library/history'))['history'],
        'shelves': await api.library(),
      },
      (data, reload) {
        final entries = rows(data['history']);
        final books = {
          for (final key in shelfNames.keys)
            for (final b in rows(data['shelves'][key] ?? [])) b['id']: b,
        };
        return Column(
          children: [
            if (entries.isEmpty)
              const Text('Your reading history will appear here.'),
            for (final r in entries)
              ListTile(
                title: Text(
                  books[r['book_id']]?['title'] ?? 'Book ${r['book_id']}',
                ),
                subtitle: Text(
                  [
                    shelfNames[r['status']]!,
                    if (r['completed_at'] != null)
                      'Completed ${r['completed_at'].toString().split('T').first}',
                    if (r['started_at'] != null)
                      'Started ${r['started_at'].toString().split('T').first}',
                  ].join(' · '),
                ),
                onTap: () async {
                  await openBook(context, api, r['book_id']);
                  if (context.mounted) reload();
                },
              ),
          ],
        );
      },
    ),
  ]);
}
