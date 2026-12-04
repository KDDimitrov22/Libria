import 'package:flutter/material.dart';
import 'data/api.dart';
import 'ui/account.dart';
import 'ui/common.dart';
import 'ui/discover.dart';
import 'ui/reader.dart';
import 'ui/scan.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  try {
    runApp(
      Libria(Api(backendUri(const String.fromEnvironment('LIBRIA_API_URL')))),
    );
  } on ApiFailure catch (error) {
    runApp(
      MaterialApp(
        home: Scaffold(
          body: SafeArea(
            child: PageBody([
              const Heading('Connect Libria'),
              Text(error.message),
            ]),
          ),
        ),
      ),
    );
  }
}

class Libria extends StatefulWidget {
  final Api api;
  const Libria(this.api, {super.key});
  @override
  State<Libria> createState() => _LibriaState();
}

class _LibriaState extends State<Libria> {
  late Future<void> restoring;
  bool expired = false;
  bool previous = false;
  @override
  void initState() {
    super.initState();
    restoring = restore();
    widget.api.addListener(changed);
  }

  Future<void> restore() async {
    try {
      await widget.api.restore();
    } on ApiFailure {
      if (widget.api.signedIn) rethrow;
      expired = true;
    }
    previous = widget.api.signedIn;
  }

  void changed() {
    setState(() {
      expired = previous && !widget.api.signedIn && widget.api.expired;
      previous = widget.api.signedIn;
    });
  }

  @override
  void dispose() {
    widget.api.removeListener(changed);
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => MaterialApp(
    key: ValueKey(widget.api.signedIn),
    title: 'Libria',
    debugShowCheckedModeBanner: false,
    theme: ThemeData(
      useMaterial3: true,
      colorScheme: ColorScheme.fromSeed(
        seedColor: forest,
        primary: forest,
        secondary: gold,
        surface: ivory,
      ),
      scaffoldBackgroundColor: ivory,
      appBarTheme: const AppBarTheme(
        backgroundColor: ivory,
        foregroundColor: forest,
        centerTitle: false,
        titleTextStyle: TextStyle(
          fontFamily: 'Georgia',
          fontSize: 24,
          color: forest,
        ),
      ),
      inputDecorationTheme: const InputDecorationTheme(
        border: OutlineInputBorder(),
      ),
      cardTheme: const CardThemeData(elevation: 0, color: Color(0xfff0ecdf)),
    ),
    home: FutureBuilder<void>(
      future: restoring,
      builder: (context, s) {
        if (s.connectionState != ConnectionState.done) {
          return const Scaffold(
            body: Center(child: CircularProgressIndicator.adaptive()),
          );
        }
        if (s.hasError) {
          return Scaffold(
            body: PageBody([
              const Heading('Reconnect to Libria'),
              Text(s.error.toString()),
              FilledButton(
                onPressed: () => setState(() => restoring = restore()),
                child: const Text('Retry'),
              ),
            ]),
          );
        }
        return widget.api.signedIn
            ? HomeShell(widget.api)
            : Welcome(widget.api, expired: expired);
      },
    ),
  );
}

class HomeShell extends StatefulWidget {
  final Api api;
  const HomeShell(this.api, {super.key});
  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  int index = 0, revision = 0;
  @override
  Widget build(BuildContext context) {
    final api = widget.api;
    final titles = [
      'Libria',
      'Catalogue',
      'Identify a book',
      'My library',
      'Profile',
    ];
    return Scaffold(
      appBar: AppBar(title: Text(titles[index])),
      body: IndexedStack(
        index: index == 2 ? 1 : 0,
        children: [
          KeyedSubtree(
            key: ValueKey((index, revision)),
            child: switch (index) {
              0 => Dashboard(api),
              1 => Catalogue(api),
              3 => LibraryPage(api),
              4 => Profile(api),
              _ => const SizedBox.shrink(),
            },
          ),
          // Keep the selected photograph and pending OCR result across tab changes.
          ScanPage(api),
        ],
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: index,
        onDestinationSelected: (i) => setState(() {
          index = i;
          revision++;
        }),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.home_outlined), label: 'Home'),
          NavigationDestination(icon: Icon(Icons.search), label: 'Books'),
          NavigationDestination(
            icon: Icon(Icons.document_scanner_outlined),
            label: 'Scan',
          ),
          NavigationDestination(
            icon: Icon(Icons.bookmarks_outlined),
            label: 'Library',
          ),
          NavigationDestination(
            icon: Icon(Icons.person_outline),
            label: 'Profile',
          ),
        ],
      ),
    );
  }
}
