import 'package:flutter/material.dart';

import '../api/api_client.dart';
import '../theme.dart';

/// Turn on two-factor sign-in (TOTP). Works with Google Authenticator, Microsoft Authenticator,
/// Aegis and similar apps. Once enabled, every sign-in asks for a 6-digit code.
class SecurityScreen extends StatefulWidget {
  const SecurityScreen({super.key, required this.api});

  final ApiClient api;

  @override
  State<SecurityScreen> createState() => _SecurityScreenState();
}

class _SecurityScreenState extends State<SecurityScreen> {
  final _code = TextEditingController();
  String? _secret;
  String? _uri;
  bool _busy = false;
  String? _message;
  bool _isError = false;

  @override
  void dispose() {
    _code.dispose();
    super.dispose();
  }

  void _show(String text, {bool error = false}) {
    setState(() {
      _message = text;
      _isError = error;
    });
  }

  Future<void> _startSetup() async {
    setState(() => _busy = true);
    try {
      final data = await widget.api.mfaSetup();
      setState(() {
        _secret = data['secret'] as String;
        _uri = data['otpauth_uri'] as String;
      });
      _show('Add this key to your authenticator app, then enter the 6-digit code it shows.');
    } on ApiException catch (e) {
      _show(e.message, error: true);
    } catch (_) {
      _show('Cannot reach the server. Try again.', error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _confirm() async {
    final code = _code.text.trim();
    if (code.length != 6) {
      _show('Enter the 6-digit code.', error: true);
      return;
    }
    setState(() => _busy = true);
    try {
      await widget.api.mfaEnable(code);
      _show('MFA is on. Sign-in will now ask for a code.');
      setState(() => _secret = null);
    } on ApiException catch (e) {
      _show(e.message, error: true);
    } catch (_) {
      _show('Cannot reach the server. Try again.', error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _signOutEverywhere() async {
    setState(() => _busy = true);
    try {
      await widget.api.revokeMySessions();
      _show('Other devices are signed out.');
    } on ApiException catch (e) {
      _show(e.message, error: true);
    } catch (_) {
      _show('Cannot reach the server. Try again.', error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Security')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const Icon(Icons.shield_outlined, color: AegisTheme.cyan),
                      const SizedBox(width: 8),
                      Text('Two-factor sign-in', style: theme.textTheme.titleMedium),
                    ],
                  ),
                  const SizedBox(height: 8),
                  const Text(
                    'Setup is safe to run more than once. MFA turns on only after you confirm '
                    'a code from your app.',
                  ),
                  const SizedBox(height: 12),
                  FilledButton.icon(
                    onPressed: _busy ? null : _startSetup,
                    icon: const Icon(Icons.qr_code_2),
                    label: const Text('Start setup'),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Sessions', style: theme.textTheme.titleMedium),
                  const SizedBox(height: 8),
                  const Text(
                    'Lost a phone or think someone else signed in? Sign out every other device. '
                    'This one stays signed in.',
                  ),
                  const SizedBox(height: 12),
                  OutlinedButton.icon(
                    onPressed: _busy ? null : _signOutEverywhere,
                    icon: const Icon(Icons.phonelink_lock_outlined),
                    label: const Text('Sign out everywhere else'),
                  ),
                ],
              ),
            ),
          ),
          if (_secret != null) ...[
            const SizedBox(height: 12),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('Setup key', style: theme.textTheme.labelLarge),
                    const SizedBox(height: 4),
                    SelectableText(_secret!, style: theme.textTheme.bodyLarge),
                    const SizedBox(height: 8),
                    Text('Or add by URI:', style: theme.textTheme.labelSmall),
                    SelectableText(_uri!, style: theme.textTheme.bodySmall),
                    const SizedBox(height: 12),
                    TextField(
                      controller: _code,
                      keyboardType: TextInputType.number,
                      maxLength: 6,
                      decoration: const InputDecoration(labelText: 'Code from your app'),
                    ),
                    const SizedBox(height: 8),
                    FilledButton(
                      onPressed: _busy ? null : _confirm,
                      child: const Text('Turn on MFA'),
                    ),
                  ],
                ),
              ),
            ),
          ],
          if (_message != null) ...[
            const SizedBox(height: 12),
            Text(
              _message!,
              style: TextStyle(
                color: _isError ? theme.colorScheme.error : AegisTheme.statusGreen,
              ),
            ),
          ],
        ],
      ),
    );
  }
}
