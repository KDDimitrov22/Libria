import 'package:flutter/material.dart';
import '../data/api.dart';

const forest = Color(0xff183c34);
const ivory = Color(0xfff8f5ed);
const gold = Color(0xff89672d);

class Heading extends StatelessWidget {
  final String text;
  const Heading(this.text, {super.key});
  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 12),
    child: Text(
      text,
      style: const TextStyle(
        fontFamily: 'Georgia',
        fontSize: 26,
        color: forest,
      ),
    ),
  );
}

class Load extends StatefulWidget {
  final Future<Json> Function() fetch;
  final Widget Function(Json, VoidCallback) builder;
  const Load(this.fetch, this.builder, {super.key});
  @override
  State<Load> createState() => _LoadState();
}

class _LoadState extends State<Load> {
  late Future<Json> future;
  @override
  void initState() {
    super.initState();
    future = widget.fetch();
  }

  void reload() => setState(() => future = widget.fetch());
  @override
  Widget build(BuildContext context) => FutureBuilder<Json>(
    future: future,
    builder: (context, s) {
      if (s.connectionState != ConnectionState.done) {
        return const Center(
          child: Padding(
            padding: EdgeInsets.all(28),
            child: CircularProgressIndicator.adaptive(),
          ),
        );
      }
      if (s.hasError) {
        return Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(s.error.toString()),
            TextButton(onPressed: reload, child: const Text('Try again')),
          ],
        );
      }
      return widget.builder(s.requireData, reload);
    },
  );
}

class BookTile extends StatelessWidget {
  final Json book;
  final String? explanation;
  final VoidCallback onTap;
  const BookTile(this.book, this.onTap, {this.explanation, super.key});
  @override
  Widget build(BuildContext context) => Card(
    child: ListTile(
      contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
      leading: SizedBox(width: 42, height: 62, child: Jacket(book)),
      title: Text(
        book['title'],
        style: const TextStyle(
          fontFamily: 'Georgia',
          fontWeight: FontWeight.w600,
        ),
      ),
      subtitle: Text(
        [
          rows(book['authors']).map((a) => a['name']).join(', '),
          ?explanation,
        ].where((s) => s.isNotEmpty).join('\n'),
      ),
      trailing: const Icon(Icons.chevron_right, size: 18),
      onTap: onTap,
    ),
  );
}

class Jacket extends StatelessWidget {
  final Json book;
  const Jacket(this.book, {super.key});
  @override
  Widget build(BuildContext context) {
    final fallback = DecoratedBox(
      decoration: BoxDecoration(
        color: [
          forest,
          const Color(0xff80564b),
          const Color(0xff68592e),
        ][(book['id'] as int) % 3],
        border: const Border(
          left: BorderSide(color: Color(0xffc7b78b), width: 4),
        ),
      ),
      child: Center(
        child: Text(
          (book['title'] as String).characters.take(1).toString(),
          style: const TextStyle(
            fontFamily: 'Georgia',
            color: ivory,
            fontSize: 26,
          ),
        ),
      ),
    );
    final url = book['cover_image_url'];
    return url is String && Uri.tryParse(url)?.scheme == 'https'
        ? Image.network(
            url,
            fit: BoxFit.cover,
            errorBuilder: (_, _, _) => fallback,
          )
        : fallback;
  }
}

class PageBody extends StatelessWidget {
  final List<Widget> children;
  const PageBody(this.children, {super.key});
  @override
  Widget build(BuildContext context) => SafeArea(
    child: ListView(
      padding: const EdgeInsets.fromLTRB(20, 8, 20, 32),
      children: [
        Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 720),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: children,
            ),
          ),
        ),
      ],
    ),
  );
}

void notice(BuildContext context, Object message) =>
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message.toString())));

Future<void> openPage(BuildContext context, String title, Widget child) =>
    Navigator.of(context).push<void>(
      MaterialPageRoute(
        builder: (_) => Scaffold(
          appBar: AppBar(title: Text(title)),
          body: child,
        ),
      ),
    );
