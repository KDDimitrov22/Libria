import 'package:flutter/material.dart';
import '../data/api.dart';
import 'common.dart';
import 'reader.dart';
import 'journal.dart';

class Dashboard extends StatelessWidget {
  final Api api;
  const Dashboard(this.api, {super.key});
  @override
  Widget build(BuildContext context) => PageBody([
    Load(
      () async => {'shelves': await api.library(), 'picks': await api.picks(5)},
      (data, reload) {
        final shelves = data['shelves'], picks = data['picks'];
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Container(
              padding: const EdgeInsets.all(24),
              decoration: BoxDecoration(
                color: forest,
                borderRadius: BorderRadius.circular(18),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Icon(
                    Icons.auto_stories_outlined,
                    color: Color(0xffcfb67e),
                  ),
                  const SizedBox(height: 18),
                  const Text(
                    'Your reading room',
                    style: TextStyle(
                      color: ivory,
                      fontFamily: 'Georgia',
                      fontSize: 32,
                    ),
                  ),
                  Text(
                    '${rows(shelves['reading']).length} currently reading · ${rows(shelves['read']).length} completed',
                    style: const TextStyle(color: ivory),
                  ),
                ],
              ),
            ),
            if (shelves['level'] is Json) ReadingLevelCard(shelves['level']),
            TextButton(
              onPressed: () async {
                await openPage(context, 'Reading journal', ReadingJournal(api));
                if (context.mounted) reload();
              },
              child: const Text('My reading progress'),
            ),
            const Heading('Picked for you'),
            if (picks['warning'] != null) Text(picks['warning']),
            if (rows(picks['recommendations']).isEmpty)
              const Text('No new recommendations yet. Explore the catalogue.'),
            for (final p in rows(picks['recommendations']))
              BookTile(p['book'], () async {
                await openBook(context, api, p['book']['id']);
                if (context.mounted) reload();
              }, explanation: p['explanation']),
            OutlinedButton(
              onPressed: () async {
                await openPage(
                  context,
                  'Recommendations',
                  Recommendations(api),
                );
                if (context.mounted) reload();
              },
              child: const Text('All recommendations'),
            ),
          ],
        );
      },
    ),
  ]);
}

class Recommendations extends StatefulWidget {
  final Api api;
  const Recommendations(this.api, {super.key});
  @override
  State<Recommendations> createState() => _RecommendationsState();
}

class _RecommendationsState extends State<Recommendations> {
  int limit = 5;
  @override
  Widget build(BuildContext context) => PageBody([
    SegmentedButton<int>(
      segments: const [
        ButtonSegment(value: 5, label: Text('Top 5')),
        ButtonSegment(value: 10, label: Text('Top 10')),
      ],
      selected: {limit},
      onSelectionChanged: (v) => setState(() => limit = v.first),
    ),
    Load(
      () => widget.api.picks(limit),
      (data, reload) => Column(
        children: [
          if (data['warning'] != null) Text(data['warning']),
          if (rows(data['recommendations']).isEmpty)
            const Text('No eligible books yet.'),
          for (final p in rows(data['recommendations']))
            BookTile(p['book'], () async {
              await openBook(context, widget.api, p['book']['id']);
              if (mounted) reload();
            }, explanation: p['explanation']),
        ],
      ),
      key: ValueKey(limit),
    ),
  ]);
}

class Catalogue extends StatefulWidget {
  final Api api;
  const Catalogue(this.api, {super.key});
  @override
  State<Catalogue> createState() => _CatalogueState();
}

class _CatalogueState extends State<Catalogue> {
  final search = TextEditingController(), genre = TextEditingController();
  String q = '', filter = '', sort = 'popularity', scope = 'all';
  int page = 1, revision = 0;
  void apply() => setState(() {
    q = search.text.trim();
    filter = genre.text.trim();
    page = 1;
    revision++;
  });
  @override
  void dispose() {
    search.dispose();
    genre.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => PageBody([
    TextField(
      controller: search,
      maxLength: 150,
      textInputAction: TextInputAction.search,
      onSubmitted: (_) => apply(),
      decoration: InputDecoration(
        labelText: 'Search books',
        counterText: '',
        suffixIcon: IconButton(
          tooltip: 'Search',
          icon: const Icon(Icons.search),
          onPressed: apply,
        ),
      ),
    ),
    ExpansionTile(
      title: const Text('Filters and sort'),
      children: [
        TextField(
          controller: genre,
          maxLength: 120,
          decoration: const InputDecoration(
            labelText: 'Genre slug',
            hintText: 'e.g. science-fiction',
            counterText: '',
          ),
          onSubmitted: (_) => apply(),
        ),
        DropdownButtonFormField(
          initialValue: scope,
          decoration: const InputDecoration(labelText: 'Search by'),
          items: const [
            DropdownMenuItem(value: 'all', child: Text('Title and author')),
            DropdownMenuItem(value: 'title', child: Text('Title')),
            DropdownMenuItem(value: 'author', child: Text('Author')),
          ],
          onChanged: (v) {
            scope = v!;
            apply();
          },
        ),
        DropdownButtonFormField(
          initialValue: sort,
          decoration: const InputDecoration(labelText: 'Sort by'),
          items: [
            for (final s in ['popularity', 'rating', 'title'])
              DropdownMenuItem(value: s, child: Text(s)),
          ],
          onChanged: (v) {
            sort = v!;
            apply();
          },
        ),
        TextButton(onPressed: apply, child: const Text('Apply filters')),
      ],
    ),
    Load(
      () => widget.api.books(
        search: q,
        genre: filter,
        scope: scope,
        sort: sort,
        page: page,
      ),
      (data, _) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Heading('${data['total']} books'),
          if (filter.isEmpty)
            Wrap(
              spacing: 6,
              children: [
                for (final tag in {
                  for (final book in rows(data['books']))
                    for (final tag in rows(book['genres']))
                      tag['slug'] as String: tag['name'] as String,
                }.entries)
                  ActionChip(
                    label: Text(tag.value),
                    onPressed: () {
                      genre.text = tag.key;
                      apply();
                    },
                  ),
              ],
            )
          else
            Align(
              alignment: Alignment.centerLeft,
              child: InputChip(
                label: Text(filter),
                onDeleted: () {
                  genre.clear();
                  apply();
                },
              ),
            ),
          if (rows(data['books']).isEmpty)
            const Text('No books match your search.'),
          for (final b in rows(data['books']))
            BookTile(b, () => openBook(context, widget.api, b['id'])),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              IconButton(
                tooltip: 'Previous page',
                onPressed: page > 1 ? () => setState(() => page--) : null,
                icon: const Icon(Icons.chevron_left),
              ),
              Text('Page $page of ${data['total_pages']}'),
              IconButton(
                tooltip: 'Next page',
                onPressed: page < data['total_pages']
                    ? () => setState(() => page++)
                    : null,
                icon: const Icon(Icons.chevron_right),
              ),
            ],
          ),
        ],
      ),
      key: ValueKey((revision, page)),
    ),
  ]);
}
