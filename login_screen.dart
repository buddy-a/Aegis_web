import 'package:flutter/material.dart';

import '../api/api_client.dart';
import 'reset_password_screen.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key, required this.api, required this.onSignedIn});

  final ApiClient api;
  final VoidCallback onSignedIn;

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _formKey = GlobalKey<FormState>();
  final _baseUrl = TextEditingController(text: kDefaultApiBase);
  final _username = TextEditingController();
  final _password = TextEditingController();
  final _mfa = TextEditingController();
  bool _busy = false;
  bool _needsMfa = false;
  String? _error;

  @override
  void dispose() {
    _baseUrl.dispose();
    _username.dispose();
    _password.dispose();
    _mfa.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    widget.api.baseUrl = _baseUrl.text.trim();
    try {
      await widget.api.login(
        _username.text.trim(),
        _password.text,
        mfaCode: _needsMfa ? _mfa.text.trim() : null,
      );
      if (!mounted) return;
      widget.onSignedIn();
    } on ApiException catch (e) {
      if (!mounted) return;
      if (e.message == 'mfa_required') {
        // The account has MFA on. Show the code field and ask again.
        setState(() {
          _needsMfa = true;
          _error = 'Enter the 6-digit code from your authenticator app.';
        });
      } else {
        setState(() => _error = e.message);
      }
    } catch (_) {
      if (mounted) {
        setState(() => _error =
            'Cannot reach the server. Check the Base URL and that the backend is running.');
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text('PROJECT AEGIS', style: theme.textTheme.headlineSmall),
                    const SizedBox(height: 4),
                    Text('Sign in to continue', style: theme.textTheme.bodyMedium),
                    const SizedBox(height: 24),
                    TextFormField(
                      controller: _baseUrl,
                      keyboardType: TextInputType.url,
                      decoration: const InputDecoration(labelText: 'Base URL'),
                      validator: (v) => (v == null || v.trim().isEmpty)
                          ? 'Enter the API address'
                          : null,
                    ),
                    const SizedBox(height: 12),
                    TextFormField(
                      controller: _username,
                      decoration: const InputDecoration(labelText: 'Username'),
                      validator: (v) => (v == null || v.trim().isEmpty)
                          ? 'Enter your username'
                          : null,
                    ),
                    const SizedBox(height: 12),
                    TextFormField(
                      controller: _password,
                      obscureText: true,
                      decoration: const InputDecoration(labelText: 'Password'),
                      validator: (v) =>
                          (v == null || v.isEmpty) ? 'Enter your password' : null,
                      onFieldSubmitted: (_) => _submit(),
                    ),
                    if (_needsMfa) ...[
                      const SizedBox(height: 12),
                      TextFormField(
                        controller: _mfa,
                        keyboardType: TextInputType.number,
                        maxLength: 6,
                        decoration: const InputDecoration(labelText: 'MFA code (6 digits)'),
                        validator: (v) => (v == null || v.trim().length != 6)
                            ? 'Enter the 6-digit code'
                            : null,
                        onFieldSubmitted: (_) => _submit(),
                      ),
                    ],
                    if (_error != null) ...[
                      const SizedBox(height: 12),
                      Text(
                        _error!,
                        style: TextStyle(color: theme.colorScheme.error),
                      ),
                    ],
                    const SizedBox(height: 20),
                    FilledButton(
                      onPressed: _busy ? null : _submit,
                      child: _busy
                          ? const SizedBox(
                              height: 18,
                              width: 18,
                              child: CircularProgressIndicator(strokeWidth: 2),
                            )
                          : const Text('Sign in'),
                    ),
                    const SizedBox(height: 8),
                    TextButton(
                      onPressed: () {
                        widget.api.baseUrl = _baseUrl.text.trim();
                        Navigator.of(context).push(
                          MaterialPageRoute(builder: (_) => ResetPasswordScreen(api: widget.api)),
                        );
                      },
                      child: const Text('Forgot password? Use a reset code'),
                    ),
                    const SizedBox(height: 8),
                    Text(
                      'No self-registration. An admin creates accounts. '
                      'Your token stays in memory and is cleared on sign-out or app close.',
                      style: theme.textTheme.labelSmall,
                      textAlign: TextAlign.center,
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
