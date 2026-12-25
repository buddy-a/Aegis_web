import 'package:flutter/material.dart';

import '../api/api_client.dart';
import '../models/admin_user.dart';
import '../theme.dart';
import '../widgets/aegis_widgets.dart';

/// Admin-only user management: list accounts, create one, change role, switch active on or off.
/// Every change is checked by the server too. The app only makes the screen convenient.
class AdminScreen extends StatefulWidget {
  const AdminScreen({super.key, required this.api});

  final ApiClient api;

  @override
  State<AdminScreen> createState() => _AdminScreenState();
}

class _AdminScreenState extends State<AdminScreen> {
  late Future<List<AdminUser>> _future;
  String? _message;
  bool _isError = false;

  @override
  void initState() {
    super.initState();
    _future = widget.api.fetchUsers();
  }

  Future<void> _reload() async {
    final next = widget.api.fetchUsers();
    setState(() => _future = next);
    try {
      await next;
    } catch (_) {
      // The FutureBuilder shows the error. Swallow it here so the refresh spinner stops.
    }
  }

  void _show(String text, {bool error = false}) {
    setState(() {
      _message = text;
      _isError = error;
    });
  }

  Future<void> _changeRole(AdminUser user, String role) async {
    try {
      await widget.api.updateUser(user.username, role: role);
      _show('${user.username} is now $role.');
      await _reload();
    } on ApiException catch (e) {
      _show(e.message, error: true);
    } catch (_) {
      _show('Cannot reach the server. Try again.', error: true);
    }
  }

  Future<void> _setActive(AdminUser user, bool active) async {
    try {
      await widget.api.updateUser(user.username, isActive: active);
      _show(active ? '${user.username} is active again.' : '${user.username} is deactivated.');
      await _reload();
    } on ApiException catch (e) {
      _show(e.message, error: true);
    } catch (_) {
      _show('Cannot reach the server. Try again.', error: true);
    }
  }

  Future<void> _issueCode(AdminUser user) async {
    try {
      final code = await widget.api.issueResetCode(user.username);
      if (!mounted) return;
      await showDialog<void>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: Text('Reset code for ${user.username}'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              SelectableText(code, style: Theme.of(ctx).textTheme.headlineSmall),
              const SizedBox(height: 8),
              const Text('Works once, for 15 minutes. Share it privately, and never post it.'),
            ],
          ),
          actions: [
            TextButton(onPressed: () => Navigator.of(ctx).pop(), child: const Text('Done')),
          ],
        ),
      );
    } on ApiException catch (e) {
      _show(e.message, error: true);
    } catch (_) {
      _show('Cannot reach the server. Try again.', error: true);
    }
  }

  Future<void> _revoke(AdminUser user) async {
    try {
      await widget.api.revokeUserSessions(user.username);
      _show('${user.username} is signed out everywhere.');
    } on ApiException catch (e) {
      _show(e.message, error: true);
    } catch (_) {
      _show('Cannot reach the server. Try again.', error: true);
    }
  }

  Future<void> _openCreate() async {
    final created = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      builder: (_) => _CreateUserSheet(api: widget.api),
    );
    if (created == true) {
      _show('Account created.');
      await _reload();
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Admin · Users')),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _openCreate,
        icon: const Icon(Icons.person_add_alt_1),
        label: const Text('New user'),
      ),
      body: RefreshIndicator(
        onRefresh: _reload,
        child: FutureBuilder<List<AdminUser>>(
          future: _future,
          builder: (context, snap) {
            if (snap.connectionState != ConnectionState.done) {
              return const LoadingView();
            }
            if (snap.hasError) {
              return ListView(
                padding: const EdgeInsets.all(16),
                children: [Text('${snap.error}', style: const TextStyle(color: AegisTheme.statusRed))],
              );
            }
            final users = snap.data ?? const <AdminUser>[];
            return ListView(
              padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
              children: [
                if (_message != null)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 12),
                    child: Text(
                      _message!,
                      style: TextStyle(
                        color: _isError ? AegisTheme.statusRed : AegisTheme.statusGreen,
                      ),
                    ),
                  ),
                if (users.isEmpty)
                  const EmptyState(
                    icon: Icons.group_outlined,
                    title: 'No accounts yet',
                    message: 'Use the New user button to create one.',
                  ),
                for (final u in users)
                  _UserCard(
                    user: u,
                    onRoleChanged: (role) => _changeRole(u, role),
                    onActiveChanged: (active) => _setActive(u, active),
                    onResetCode: () => _issueCode(u),
                    onRevoke: () => _revoke(u),
                  ),
              ],
            );
          },
        ),
      ),
    );
  }
}

class _UserCard extends StatelessWidget {
  const _UserCard({
    required this.user,
    required this.onRoleChanged,
    required this.onActiveChanged,
    required this.onResetCode,
    required this.onRevoke,
  });

  final AdminUser user;
  final ValueChanged<String> onRoleChanged;
  final ValueChanged<bool> onActiveChanged;
  final VoidCallback onResetCode;
  final VoidCallback onRevoke;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(user.username, style: theme.textTheme.titleMedium),
                ),
                if (user.mfaEnabled)
                  const Tooltip(
                    message: 'MFA on',
                    child: Icon(Icons.verified_user_outlined, size: 18, color: AegisTheme.cyan),
                  ),
                PopupMenuButton<String>(
                  tooltip: 'More actions',
                  onSelected: (action) {
                    if (action == 'code') onResetCode();
                    if (action == 'revoke') onRevoke();
                  },
                  itemBuilder: (_) => const [
                    PopupMenuItem(value: 'code', child: Text('Issue reset code')),
                    PopupMenuItem(value: 'revoke', child: Text('Sign out everywhere')),
                  ],
                ),
              ],
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                const Text('Role:'),
                const SizedBox(width: 8),
                DropdownButton<String>(
                  value: user.role,
                  items: [
                    for (final r in kRoles) DropdownMenuItem(value: r, child: Text(r)),
                  ],
                  onChanged: (value) {
                    if (value != null && value != user.role) onRoleChanged(value);
                  },
                ),
              ],
            ),
            SwitchListTile(
              contentPadding: EdgeInsets.zero,
              title: const Text('Active'),
              subtitle: Text(user.isActive
                  ? 'Can sign in'
                  : 'Blocked from signing in'),
              value: user.isActive,
              onChanged: onActiveChanged,
            ),
          ],
        ),
      ),
    );
  }
}

/// Bottom sheet to create an account. Returns true on success.
class _CreateUserSheet extends StatefulWidget {
  const _CreateUserSheet({required this.api});

  final ApiClient api;

  @override
  State<_CreateUserSheet> createState() => _CreateUserSheetState();
}

class _CreateUserSheetState extends State<_CreateUserSheet> {
  final _username = TextEditingController();
  final _password = TextEditingController();
  String _role = 'analyst';
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _username.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final name = _username.text.trim();
    final pass = _password.text;
    if (name.length < 3) {
      setState(() => _error = 'Username needs at least 3 characters.');
      return;
    }
    if (pass.length < 12) {
      setState(() => _error = 'Password needs at least 12 characters.');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await widget.api.createUser(username: name, password: pass, role: _role);
      if (mounted) Navigator.of(context).pop(true);
    } on ApiException catch (e) {
      setState(() => _error = e.message);
    } catch (_) {
      setState(() => _error = 'Cannot reach the server. Try again.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final insets = MediaQuery.of(context).viewInsets.bottom;
    return Padding(
      padding: EdgeInsets.fromLTRB(16, 16, 16, 16 + insets),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('New account', style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: 12),
          TextField(
            controller: _username,
            decoration: const InputDecoration(labelText: 'Username'),
          ),
          const SizedBox(height: 8),
          TextField(
            controller: _password,
            obscureText: true,
            decoration: const InputDecoration(labelText: 'Password (12+ characters)'),
          ),
          const SizedBox(height: 8),
          DropdownButtonFormField<String>(
            value: _role,
            decoration: const InputDecoration(labelText: 'Role'),
            items: [
              for (final r in kRoles) DropdownMenuItem(value: r, child: Text(r)),
            ],
            onChanged: (v) => setState(() => _role = v ?? _role),
          ),
          if (_error != null) ...[
            const SizedBox(height: 8),
            Text(_error!, style: const TextStyle(color: AegisTheme.statusRed)),
          ],
          const SizedBox(height: 12),
          FilledButton(
            onPressed: _busy ? null : _submit,
            child: Text(_busy ? 'Creating…' : 'Create account'),
          ),
        ],
      ),
    );
  }
}
