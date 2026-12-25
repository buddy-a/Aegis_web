import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/widgets.dart';

import 'api/api_client.dart';
import 'screens/admin_screen.dart';
import 'screens/cyber_screen.dart';
import 'screens/export_screen.dart';
import 'screens/globe_screen.dart';
import 'screens/home_screen.dart';
import 'screens/investigate_screen.dart';
import 'screens/login_screen.dart';
import 'screens/module_screen.dart';
import 'screens/notifications_screen.dart';
import 'screens/security_screen.dart';
import 'screens/vault_screen.dart';
import 'theme.dart';
import 'util/theme_store.dart';

void main() {
  runApp(const AegisApp());
}

class AegisApp extends StatefulWidget {
  const AegisApp({super.key});

  @override
  State<AegisApp> createState() => _AegisAppState();
}

class _AegisAppState extends State<AegisApp> {
  final ApiClient _api = ApiClient(baseUrl: kDefaultApiBase);
  bool _signedIn = false;
  ThemeMode _mode = ThemeMode.dark;

  @override
  void initState() {
    super.initState();
    loadThemeMode().then((mode) {
      if (mounted) setState(() => _mode = mode);
    });
  }

  void _toggleTheme() {
    final next = _mode == ThemeMode.dark ? ThemeMode.light : ThemeMode.dark;
    setState(() => _mode = next);
    saveThemeMode(next);
  }

  void _signOut() {
    _api.signOut();
    setState(() => _signedIn = false);
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'PROJECT AEGIS',
      debugShowCheckedModeBanner: false,
      theme: AegisTheme.light(),
      darkTheme: AegisTheme.dark(),
      themeMode: _mode,
      builder: (context, child) {
        final media = MediaQuery.of(context);
        return MediaQuery(
          // Respect large system fonts, up to 2x, so layouts do not break.
          data: media.copyWith(
            textScaler: media.textScaler.clamp(minScaleFactor: 1.0, maxScaleFactor: 2.0),
          ),
          child: ColoredBox(
            color: Theme.of(context).scaffoldBackgroundColor,
            // On tablets the content stays in a readable column instead of stretching edge to edge.
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 720),
                child: child,
              ),
            ),
          ),
        );
      },
      home: _signedIn
          ? AegisShell(
              api: _api,
              onSignOut: _signOut,
              mode: _mode,
              onToggleTheme: _toggleTheme,
            )
          : LoginScreen(
              api: _api,
              onSignedIn: () => setState(() => _signedIn = true),
            ),
    );
  }
}

class AegisShell extends StatefulWidget {
  const AegisShell({
    super.key,
    required this.api,
    required this.onSignOut,
    required this.mode,
    required this.onToggleTheme,
  });

  final ApiClient api;
  final VoidCallback onSignOut;
  final ThemeMode mode;
  final VoidCallback onToggleTheme;

  @override
  State<AegisShell> createState() => _AegisShellState();
}

class _AegisShellState extends State<AegisShell> with WidgetsBindingObserver {
  static const _pollEvery = Duration(minutes: 1);
  // Auto-lock: sign out after 10 minutes without touching the screen, or after 5 minutes in the background.
  static const _idleLimit = Duration(minutes: 10);
  static const _backgroundLimit = Duration(minutes: 5);

  Timer? _idleTimer;
  DateTime? _pausedAt;

  int _index = 0;
  String? _role;
  int _unread = 0;
  DateTime _lastCheck = DateTime.now();
  Timer? _timer;

  bool get _isAdmin => _role == 'admin';
  bool get _canExport => _role == 'admin' || _role == 'analyst';

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _loadRole();
    // Checks for new alerts and news while the app is open. Nothing is pushed to the phone.
    _timer = Timer.periodic(_pollEvery, (_) => _poll());
    _resetIdle();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _timer?.cancel();
    _idleTimer?.cancel();
    super.dispose();
  }

  void _resetIdle() {
    _idleTimer?.cancel();
    _idleTimer = Timer(_idleLimit, _lockOut);
  }

  /// Signs out and clears the token from memory. The next open needs the password again.
  void _lockOut() {
    if (mounted) widget.onSignOut();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.paused || state == AppLifecycleState.hidden) {
      _pausedAt ??= DateTime.now();
      return;
    }
    if (state == AppLifecycleState.resumed) {
      final paused = _pausedAt;
      _pausedAt = null;
      if (paused != null && DateTime.now().difference(paused) > _backgroundLimit) {
        _lockOut();
        return;
      }
      _resetIdle();
    }
  }

  /// Only admins see the Admin button, and only admins and analysts see Export.
  /// The server checks every call anyway.
  Future<void> _loadRole() async {
    try {
      final role = await widget.api.fetchRole();
      if (mounted) setState(() => _role = role);
    } catch (_) {
      // Without a role the admin buttons stay hidden. Other modules still work.
    }
  }

  /// Counts what appeared since the last successful check. A failed check keeps the old time,
  /// so the next one still covers the gap.
  Future<void> _poll() async {
    final checkedAt = DateTime.now();
    try {
      final summary = await widget.api.fetchNotifications(_lastCheck);
      _lastCheck = checkedAt;
      if (mounted && summary.total > 0) {
        setState(() => _unread += summary.total);
      }
    } catch (_) {
      // Keep _lastCheck. The next poll retries the same window.
    }
  }

  void _openNotifications() {
    setState(() => _unread = 0);
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => NotificationsScreen(
          api: widget.api,
          canSync: _canExport,
        ),
      ),
    );
  }

  // The five modules from the brief's bottom navigation.
  static const _modules = <ModuleSpec>[
    ModuleSpec('Home', Icons.dashboard_outlined, Icons.dashboard,
        'Command Center', 'Global activity, alerts and system status.'),
    ModuleSpec('Globe', Icons.public_outlined, Icons.public,
        'Global Intelligence', 'Global events on a map, from public sources.'),
    ModuleSpec('Investigate', Icons.search_outlined, Icons.search,
        'AI Investigator', 'Upload text documents to pull out emails, links, IPs and dates.'),
    ModuleSpec('Cyber', Icons.shield_outlined, Icons.shield,
        'Cyber Defense', 'Import login logs and review defensive alerts.'),
    ModuleSpec('Vault', Icons.lock_outline, Icons.lock,
        'Secure Vault', 'Encrypted file storage with owner-controlled sharing.'),
  ];

  @override
  Widget build(BuildContext context) {
    final spec = _modules[_index];
    // Any touch counts as activity and restarts the idle timer.
    return Listener(
      behavior: HitTestBehavior.translucent,
      onPointerDown: (_) => _resetIdle(),
      child: Scaffold(
      appBar: AppBar(
        title: Text('PROJECT AEGIS · ${spec.title}'),
        actions: [
          IconButton(
            tooltip: modeLabel(widget.mode),
            icon: Icon(widget.mode == ThemeMode.dark
                ? Icons.light_mode_outlined
                : Icons.dark_mode_outlined),
            onPressed: widget.onToggleTheme,
          ),
          IconButton(
            tooltip: 'Alerts and news',
            icon: Badge(
              isLabelVisible: _unread > 0,
              label: Text('$_unread'),
              child: const Icon(Icons.notifications_outlined),
            ),
            onPressed: _openNotifications,
          ),
          if (_canExport)
            IconButton(
              tooltip: 'Export data',
              icon: const Icon(Icons.table_chart_outlined),
              onPressed: () => Navigator.of(context).push(
                MaterialPageRoute(
                  builder: (_) => ExportScreen(api: widget.api, isAdmin: _isAdmin),
                ),
              ),
            ),
          if (_isAdmin)
            IconButton(
              tooltip: 'Admin',
              icon: const Icon(Icons.admin_panel_settings_outlined),
              onPressed: () => Navigator.of(context).push(
                MaterialPageRoute(builder: (_) => AdminScreen(api: widget.api)),
              ),
            ),
          IconButton(
            tooltip: 'Security',
            icon: const Icon(Icons.shield_outlined),
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute(builder: (_) => SecurityScreen(api: widget.api)),
            ),
          ),
          IconButton(
            tooltip: 'Sign out',
            icon: const Icon(Icons.logout),
            onPressed: widget.onSignOut,
          ),
        ],
      ),
      body: switch (_index) {
        0 => HomeScreen(api: widget.api),
        1 => GlobeScreen(api: widget.api),
        2 => InvestigateScreen(api: widget.api),
        3 => CyberScreen(api: widget.api),
        4 => VaultScreen(api: widget.api),
        _ => ModuleScreen(spec: spec),
      },
      bottomNavigationBar: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          NavigationBar(
            selectedIndex: _index,
            onDestinationSelected: (i) => setState(() => _index = i),
            destinations: [
              for (final m in _modules)
                NavigationDestination(
                  label: m.label,
                  icon: Icon(m.icon),
                  selectedIcon: Icon(m.selectedIcon),
                ),
            ],
          ),
          const SafeArea(
            top: false,
            child: Padding(
              padding: EdgeInsets.symmetric(vertical: 4),
              child: Text(
                'BUDDY😈',
                textAlign: TextAlign.center,
                style: TextStyle(fontSize: 12, letterSpacing: 2),
              ),
            ),
          ),
        ],
      ),
      ),
    );
  }
}

String modeLabel(ThemeMode mode) =>
    mode == ThemeMode.dark ? 'Switch to light' : 'Switch to dark';
