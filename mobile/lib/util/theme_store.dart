import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Remembers the light or dark choice on this phone. If storage fails, the app still works
/// and falls back to dark for this session.
const _key = 'aegis_theme_mode';

Future<ThemeMode> loadThemeMode() async {
  try {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(_key) == 'light' ? ThemeMode.light : ThemeMode.dark;
  } catch (_) {
    return ThemeMode.dark;
  }
}

Future<void> saveThemeMode(ThemeMode mode) async {
  try {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_key, mode == ThemeMode.light ? 'light' : 'dark');
  } catch (_) {
    // Not saved. The choice still applies for this session.
  }
}
