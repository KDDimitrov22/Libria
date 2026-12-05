import 'package:flutter/material.dart';
import '../data/api.dart';
import 'common.dart';
import 'reader.dart' show openBook;

/// The authenticated journal API supplies allowed actions and privacy-filtered data.
/// Flutter renders native controls; award amounts and eligibility stay on the server.
class ReadingJournal extends StatefulWidget {
  final Api api;
  final int? book;
  const ReadingJournal(this.api, {this.book, super.key});
  @override
  State<ReadingJournal> createState() => _ReadingJournalState();
}

class ReadingLevelCard extends StatelessWidget {
  final Json level;
  final double from;
  const ReadingLevelCard(this.level, {this.from = 0, super.key});
  @override
  Widget build(BuildContext context) => Card(
    child: Padding(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            "Level ${level['level']} · ${level['title']}",
            style: Theme.of(context).textTheme.titleLarge,
          ),
          const SizedBox(height: 8),
          TweenAnimationBuilder<double>(
            tween: Tween(begin: from, end: (level['percent'] as num) / 100),
            duration: MediaQuery.disableAnimationsOf(context)
                ? Duration.zero
                : const Duration(milliseconds: 420),
            builder: (_, value, child) => LinearProgressIndicator(
              value: value,
              semanticsLabel: 'Experience progress',
            ),
          ),
          const SizedBox(height: 8),
          Text(
            "${level['xp']} lifetime XP · ${level['percent']}% · ${level['remaining']} XP to next level",
          ),
        ],
      ),
    ),
  );
}

class _ReadingJournalState extends State<ReadingJournal> {
  late Json query;
  late Future<Json> page;
  bool saving = false;
  double from = 0;
  @override
  void initState() {
    super.initState();
    query = widget.book == null
        ? {'view': 'overview'}
        : {'view': 'book', 'book': widget.book};
    page = fetch();
  }

  Future<Json> fetch() => widget.api.call('GET', 'journal', query: query);
  void navigate(Json next) => setState(() {
    query = next;
    page = fetch();
  });
  Future<void> submit(String action, Json values, Json level) async {
    if (action == 'navigate') {
      navigate(values);
      return;
    }
    setState(() => saving = true);
    try {
      final result = await widget.api.call(
        'POST',
        'journal/actions',
        data: {...values, 'action': action},
      );
      if (!mounted) return;
      final next = result['level'] as Json;
      final advanced = (next['level'] as int) > (level['level'] as int);
      from = advanced ? 0 : (level['percent'] as num) / 100;
      notice(
        context,
        advanced
            ? "Congratulations on reaching level ${next['level']}!"
            : 'Saved.',
      );
      navigate(
        action == 'block' || action == 'remove' ? {'view': 'friends'} : query,
      );
    } catch (e) {
      if (mounted) notice(context, e);
    } finally {
      if (mounted) setState(() => saving = false);
    }
  }

  Widget links(List<Json> items) => Wrap(
    spacing: 6,
    children: [
      for (final item in items)
        TextButton(
          onPressed: saving ? null : () => navigate(item['params'] as Json),
          child: Text(item['label']),
        ),
    ],
  );
  @override
  Widget build(BuildContext context) => FutureBuilder<Json>(
    future: page,
    builder: (context, snapshot) {
      if (snapshot.connectionState != ConnectionState.done) {
        return const Center(child: CircularProgressIndicator.adaptive());
      }
      if (snapshot.hasError) {
        return PageBody([
          Text(snapshot.error.toString()),
          TextButton(
            onPressed: () => navigate(query),
            child: const Text('Try again'),
          ),
        ]);
      }
      final data = snapshot.requireData, level = data['level'] as Json;
      return PageBody([
        Heading(data['title']),
        if (data['view'] == 'book')
          TextButton(
            onPressed: () => openBook(
              context,
              widget.api,
              int.parse(query['book'].toString()),
            ),
            child: const Text('Catalogue details and shelf actions'),
          ),
        ReadingLevelCard(level, from: from),
        links(rows(data['navigation'])),
        if (saving) const LinearProgressIndicator(),
        for (final panel in rows(data['panels']))
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Heading(panel['title']),
                  for (final line in panel['lines']) Text(line),
                  if (panel['table'] != null)
                    SingleChildScrollView(
                      scrollDirection: Axis.horizontal,
                      child: DataTable(
                        columns: [
                          for (final col in panel['table']['headers'])
                            DataColumn(label: Text(col)),
                        ],
                        rows: [
                          for (final row in panel['table']['rows'])
                            DataRow(
                              cells: [
                                for (final cell in row) DataCell(Text('$cell')),
                              ],
                            ),
                        ],
                      ),
                    ),
                  links(rows(panel['links'])),
                  for (final form in rows(panel['forms']))
                    JournalForm(
                      form,
                      saving,
                      (values) => submit(form['action'], values, level),
                    ),
                ],
              ),
            ),
          ),
      ]);
    },
  );
}

class JournalForm extends StatefulWidget {
  final Json form;
  final bool disabled;
  final ValueChanged<Json> submit;
  const JournalForm(this.form, this.disabled, this.submit, {super.key});
  @override
  State<JournalForm> createState() => _JournalFormState();
}

class _JournalFormState extends State<JournalForm> {
  final values = <String, dynamic>{};
  @override
  Widget build(BuildContext context) {
    final fields = rows(widget.form['fields']);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final field in fields)
          if (rows(field['choices']).isNotEmpty)
            DropdownButtonFormField<String>(
              initialValue: field['value'],
              isExpanded: true,
              decoration: InputDecoration(labelText: field['label']),
              items: [
                for (final c in rows(field['choices']))
                  DropdownMenuItem<String>(
                    value: c['value'],
                    child: Text(c['label']),
                  ),
              ],
              onChanged: widget.disabled
                  ? null
                  : (v) => values[field['key']] = v,
            )
          else
            TextFormField(
              initialValue: field['value'],
              decoration: InputDecoration(labelText: field['label']),
              keyboardType:
                  ['total', 'position', 'target'].contains(field['key'])
                  ? TextInputType.number
                  : TextInputType.text,
              enabled: !widget.disabled,
              onChanged: (v) => values[field['key']] = v,
            ),
        OutlinedButton(
          onPressed: widget.disabled
              ? null
              : () => widget.submit({
                  ...widget.form['fixed'] as Json,
                  for (final f in fields)
                    f['key']: values[f['key']] ?? f['value'],
                }),
          child: Text(widget.form['label']),
        ),
      ],
    );
  }
}
