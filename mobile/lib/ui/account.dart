import 'package:flutter/material.dart';
import '../data/api.dart';
import 'common.dart';
import 'journal.dart';

class Welcome extends StatelessWidget {
  final Api api;
  final bool expired;
  const Welcome(this.api, {super.key, this.expired = false});
  @override
  Widget build(BuildContext context) => Scaffold(
    body: PageBody([
      Container(
        margin: const EdgeInsets.only(top: 36, bottom: 22),
        padding: const EdgeInsets.fromLTRB(26, 38, 26, 38),
        decoration: BoxDecoration(
          color: forest,
          borderRadius: BorderRadius.circular(20),
        ),
        child: const Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(
              Icons.auto_stories_outlined,
              color: Color(0xffd5bd85),
              size: 50,
            ),
            SizedBox(height: 32),
            Text(
              'Libria',
              style: TextStyle(
                fontFamily: 'Georgia',
                fontSize: 54,
                color: ivory,
              ),
            ),
            Text(
              'Find your next good book.',
              style: TextStyle(
                fontFamily: 'Georgia',
                fontSize: 24,
                color: ivory,
              ),
            ),
          ],
        ),
      ),
      const Text(
        'Discover books chosen for your reading tastes, keep your own shelves, or identify a book from its cover.',
      ),
      const SizedBox(height: 24),
      if (expired) const Text('Your session expired. Please sign in again.'),
      FilledButton(
        onPressed: () => openPage(context, 'Sign in', AuthForm(api, false)),
        child: const Text('Sign in'),
      ),
      OutlinedButton(
        onPressed: () =>
            openPage(context, 'Create account', AuthForm(api, true)),
        child: const Text('Create account'),
      ),
    ]),
  );
}

class AuthForm extends StatefulWidget {
  final Api api;
  final bool registration;
  const AuthForm(this.api, this.registration, {super.key});
  @override
  State<AuthForm> createState() => _AuthFormState();
}

class _AuthFormState extends State<AuthForm> {
  final form = GlobalKey<FormState>();
  final email = TextEditingController(),
      name = TextEditingController(),
      password = TextEditingController();
  bool busy = false, registered = false;
  String? error;
  @override
  void dispose() {
    email.dispose();
    name.dispose();
    password.dispose();
    super.dispose();
  }

  Future<void> submit() async {
    if (!form.currentState!.validate()) return;
    setState(() {
      busy = true;
      error = null;
    });
    try {
      if (widget.registration && !registered) {
        await widget.api.register(
          name.text.trim(),
          email.text.trim(),
          password.text,
        );
        registered = true;
      }
      await widget.api.signIn(email.text.trim(), password.text);
    } catch (e) {
      if (mounted) setState(() => error = e.toString());
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => PageBody([
    Form(
      key: form,
      child: AutofillGroup(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (widget.registration && !registered)
              TextFormField(
                controller: name,
                autofillHints: const [AutofillHints.newUsername],
                decoration: const InputDecoration(labelText: 'Username'),
                validator: (s) => RegExp(r'^\w{3,50}$').hasMatch(s ?? '')
                    ? null
                    : 'Use 3–50 letters, numbers or underscores.',
              ),
            const SizedBox(height: 12),
            TextFormField(
              controller: email,
              autofillHints: const [AutofillHints.email],
              decoration: const InputDecoration(labelText: 'Email'),
              keyboardType: TextInputType.emailAddress,
              autocorrect: false,
              validator: (s) => s == null || !s.contains('@')
                  ? 'Enter your email address.'
                  : null,
            ),
            const SizedBox(height: 12),
            TextFormField(
              controller: password,
              obscureText: true,
              autocorrect: false,
              enableSuggestions: false,
              autofillHints: [
                widget.registration
                    ? AutofillHints.newPassword
                    : AutofillHints.password,
              ],
              decoration: const InputDecoration(labelText: 'Password'),
              validator: (s) => (s ?? '').isEmpty
                  ? 'Enter your password.'
                  : widget.registration && !registered && s!.length < 12
                  ? 'Use at least 12 characters.'
                  : null,
            ),
            const SizedBox(height: 16),
            if (error != null)
              Text(
                error!,
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            FilledButton(
              onPressed: busy ? null : submit,
              child: Text(
                busy
                    ? 'Please wait…'
                    : widget.registration && !registered
                    ? 'Create account'
                    : 'Sign in',
              ),
            ),
          ],
        ),
      ),
    ),
  ]);
}

class Profile extends StatelessWidget {
  final Api api;
  const Profile(this.api, {super.key});
  @override
  Widget build(BuildContext context) => PageBody([
    Load(() => api.call('GET', 'auth/me'), (data, reload) {
      final u = data['user'];
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Heading(u['username']),
          if (data['level'] is Json) ReadingLevelCard(data['level']),
          OutlinedButton.icon(
            onPressed: () async {
              await openPage(context, 'Reading journal', ReadingJournal(api));
              if (context.mounted) reload();
            },
            icon: const Icon(Icons.auto_stories_outlined),
            label: const Text('Reading journal and friends'),
          ),
          Text(u['email']),
          if (u['bio'] != null) Text(u['bio']),
          const Divider(),
          ListTile(
            title: const Text('Reading preferences'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () =>
                openPage(context, 'Reading preferences', Preferences(api)),
          ),
          OutlinedButton(
            onPressed: () async {
              try {
                await api.signOut();
              } catch (e) {
                if (context.mounted) notice(context, e);
              }
            },
            child: const Text('Sign out'),
          ),
        ],
      );
    }),
  ]);
}

class Preferences extends StatelessWidget {
  final Api api;
  const Preferences(this.api, {super.key});
  @override
  Widget build(BuildContext context) => PageBody([
    Load(
      () async => {
        'prefs': await api.call('GET', 'preferences'),
        'choices': await api.call('GET', 'preferences/choices'),
      },
      (data, _) => PreferenceForm(api, data),
    ),
  ]);
}

class PreferenceForm extends StatefulWidget {
  final Api api;
  final Json data;
  const PreferenceForm(this.api, this.data, {super.key});
  @override
  State<PreferenceForm> createState() => _PreferenceFormState();
}

class _PreferenceFormState extends State<PreferenceForm> {
  late final genres = Set<int>.from(widget.data['prefs']['genre_ids']),
      authors = Set<int>.from(widget.data['prefs']['author_ids']);
  late String mode = widget.data['prefs']['mode'];
  bool busy = false;
  @override
  Widget build(BuildContext context) {
    final choices = widget.data['choices'];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final (label, items, selection) in [
          ('Preferred genres', rows(choices['genres']), genres),
          ('Favourite authors', rows(choices['authors']), authors),
        ]) ...[
          Heading(label),
          if (items.isEmpty) const Text('No choices available.'),
          Wrap(
            spacing: 8,
            children: [
              for (final item in items)
                FilterChip(
                  label: Text(item['name']),
                  selected: selection.contains(item['id']),
                  onSelected: busy
                      ? null
                      : (yes) => setState(() {
                          if (yes) {
                            selection.add(item['id']);
                          } else {
                            selection.remove(item['id']);
                          }
                        }),
                ),
            ],
          ),
        ],
        const Heading('Recommendation style'),
        DropdownButton<String>(
          value: mode,
          items: [
            for (final m in choices['modes'])
              DropdownMenuItem(value: m as String, child: Text(m)),
          ],
          onChanged: busy ? null : (v) => setState(() => mode = v!),
        ),
        FilledButton(
          onPressed: busy
              ? null
              : () async {
                  setState(() => busy = true);
                  try {
                    await widget.api.call(
                      'PUT',
                      'preferences',
                      data: {
                        'genre_ids': genres.toList(),
                        'author_ids': authors.toList(),
                        'mode': mode,
                      },
                    );
                    if (context.mounted) Navigator.pop(context);
                  } catch (e) {
                    if (context.mounted) notice(context, e);
                  } finally {
                    if (mounted) setState(() => busy = false);
                  }
                },
          child: const Text('Save preferences'),
        ),
      ],
    );
  }
}
