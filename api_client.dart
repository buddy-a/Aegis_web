import 'dart:convert';

import 'package:http/http.dart' as http;

import '../models/admin_user.dart';
import '../models/news_notifications.dart';
import '../models/analytics.dart';
import '../models/command_summary.dart';
import '../models/cyber_alerts.dart';
import '../models/earth.dart';
import '../models/document.dart';
import '../models/globe_event.dart';
import '../models/graph.dart';
import '../models/vault_file.dart';

/// Default backend address. On a phone, change it on the login screen to your hosted API URL.
const String kDefaultApiBase = 'http://127.0.0.1:8000';

class ApiException implements Exception {
  ApiException(this.message);

  final String message;

  @override
  String toString() => message;
}

class ApiClient {
  ApiClient({required this.baseUrl, http.Client? client, String? token})
      : _client = client ?? http.Client(),
        _token = token;

  String baseUrl;
  final http.Client _client;
  String? _token;

  bool get isSignedIn => _token != null;

  /// Sign in. If the account has MFA, the server answers "mfa_required" until a code is sent.
  Future<void> login(String username, String password, {String? mfaCode}) async {
    final res = await _client.post(
      Uri.parse('$baseUrl/api/auth/login'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({
        'username': username,
        'password': password,
        if (mfaCode != null && mfaCode.isNotEmpty) 'mfa_code': mfaCode,
      }),
    );
    if (res.statusCode != 200) {
      throw ApiException(_detail(res, 'Sign-in failed'));
    }
    final body = jsonDecode(res.body) as Map<String, dynamic>;
    _token = body['access_token'] as String;
  }

  Future<CommandSummary> fetchSummary() async {
    final res = await _client.get(
      Uri.parse('$baseUrl/api/command/summary'),
      headers: _authHeaders(),
    );
    if (res.statusCode == 401) {
      _token = null;
      throw ApiException('Session expired. Please sign in again.');
    }
    if (res.statusCode != 200) {
      throw ApiException(_detail(res, 'Could not load the summary'));
    }
    return CommandSummary.fromJson(jsonDecode(res.body) as Map<String, dynamic>);
  }

  /// Events with coordinates for the Globe map. [category] is null for all categories.
  Future<List<GlobeEvent>> fetchGlobeEvents({String? category}) async {
    final query = category == null ? '' : '?category=$category';
    final res = await _client.get(
      Uri.parse('$baseUrl/api/globe/events$query'),
      headers: _authHeaders(),
    );
    if (res.statusCode == 401) {
      _token = null;
      throw ApiException('Session expired. Please sign in again.');
    }
    if (res.statusCode != 200) {
      throw ApiException(_detail(res, 'Could not load Globe events'));
    }
    final body = jsonDecode(res.body) as Map<String, dynamic>;
    final items = body['items'] as List<dynamic>;
    return items
        .map((e) => GlobeEvent.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  /// Document list for the Investigate tab.
  Future<List<DocumentSummary>> fetchDocuments() async {
    final res = await _client.get(
      Uri.parse('$baseUrl/api/documents'),
      headers: _authHeaders(),
    );
    final body = _decodeOrThrow(res, 'Could not load documents');
    final items = body['items'] as List<dynamic>;
    return items
        .map((e) => DocumentSummary.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  /// One document with its content, entities and timeline.
  Future<DocumentDetail> fetchDocument(int id) async {
    final res = await _client.get(
      Uri.parse('$baseUrl/api/documents/$id'),
      headers: _authHeaders(),
    );
    return DocumentDetail.fromJson(_decodeOrThrow(res, 'Could not open document'));
  }

  /// Upload a plain-text file. The backend returns the full detail on success.
  Future<DocumentDetail> uploadDocument(String filename, List<int> bytes) async {
    final req = http.MultipartRequest('POST', Uri.parse('$baseUrl/api/documents'))
      ..headers.addAll(_authHeaders())
      ..files.add(http.MultipartFile.fromBytes('file', bytes, filename: filename));
    final streamed = await _client.send(req);
    final res = await http.Response.fromStream(streamed);
    return DocumentDetail.fromJson(_decodeOrThrow(res, 'Upload failed'));
  }

  /// Shared response handling: 401 clears the session, other errors use the backend's detail.
  Map<String, dynamic> _decodeOrThrow(http.Response res, String fallback) {
    if (res.statusCode == 401) {
      _token = null;
      throw ApiException('Session expired. Please sign in again.');
    }
    if (res.statusCode != 200 && res.statusCode != 201) {
      throw ApiException(_detail(res, fallback));
    }
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  /// Defensive alerts computed from the imported login logs.
  Future<CyberAlerts> fetchCyberAlerts() async {
    final res = await _client.get(
      Uri.parse('$baseUrl/api/cyber/alerts'),
      headers: _authHeaders(),
    );
    return CyberAlerts.fromJson(_decodeOrThrow(res, 'Could not load alerts'));
  }

  /// Import a JSON file of login events. [rawJson] is the file's text, sent as-is.
  Future<int> importCyberLogs(String rawJson) async {
    final res = await _client.post(
      Uri.parse('$baseUrl/api/cyber/logs'),
      headers: {..._authHeaders(), 'Content-Type': 'application/json'},
      body: rawJson,
    );
    final body = _decodeOrThrow(res, 'Import failed');
    return body['accepted'] as int;
  }

  /// Files you own or were granted. [category] is null for all.
  Future<List<VaultFile>> fetchVaultFiles({String? category}) async {
    final query = category == null ? '' : '?category=$category';
    final res = await _client.get(
      Uri.parse('$baseUrl/api/vault/files$query'),
      headers: _authHeaders(),
    );
    final body = _decodeOrThrow(res, 'Could not load the vault');
    return (body['items'] as List<dynamic>)
        .map((e) => VaultFile.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  /// Encrypt and store a file on the server. Only the owner gets the audit trail later.
  Future<VaultFile> uploadVaultFile(String filename, List<int> bytes, String category) async {
    final req = http.MultipartRequest('POST', Uri.parse('$baseUrl/api/vault/files'))
      ..headers.addAll(_authHeaders())
      ..fields['category'] = category
      ..files.add(http.MultipartFile.fromBytes('file', bytes, filename: filename));
    final streamed = await _client.send(req);
    final res = await http.Response.fromStream(streamed);
    return VaultFile.fromJson(_decodeOrThrow(res, 'Upload failed'));
  }

  /// Owner-only. Returns who did what to the file, newest first.
  Future<List<VaultAuditEntry>> fetchVaultAudit(int fileId) async {
    final res = await _client.get(
      Uri.parse('$baseUrl/api/vault/files/$fileId/audit'),
      headers: _authHeaders(),
    );
    if (res.statusCode == 401) {
      _token = null;
      throw ApiException('Session expired. Please sign in again.');
    }
    if (res.statusCode != 200) {
      throw ApiException(_detail(res, 'Could not load the audit trail'));
    }
    final list = jsonDecode(res.body) as List<dynamic>;
    return list
        .map((e) => VaultAuditEntry.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  /// Owner-only. Removes the file and its grants. The audit trail is kept.
  Future<void> deleteVaultFile(int fileId) async {
    final res = await _client.delete(
      Uri.parse('$baseUrl/api/vault/files/$fileId'),
      headers: _authHeaders(),
    );
    if (res.statusCode == 401) {
      _token = null;
      throw ApiException('Session expired. Please sign in again.');
    }
    if (res.statusCode != 204) {
      throw ApiException(_detail(res, 'Could not delete the file'));
    }
  }

  /// Intelligence graph built from stored documents and events.
  Future<GraphData> fetchGraph() async {
    final res = await _client.get(
      Uri.parse('$baseUrl/api/graph'),
      headers: _authHeaders(),
    );
    return GraphData.fromJson(_decodeOrThrow(res, 'Could not load the graph'));
  }

  /// Pulls the public USGS feed on the server. Throws ApiException (502) if the feed is unreachable.
  Future<int> syncEarthFeed() async {
    final res = await _client.post(
      Uri.parse('$baseUrl/api/earth/sync'),
      headers: _authHeaders(),
    );
    final body = _decodeOrThrow(res, 'Sync failed');
    return body['inserted'] as int;
  }

  /// Environment events from the last [days], optionally within [radiusKm] of a point.
  Future<List<EarthEvent>> fetchEarthEvents({
    int days = 30,
    double? lat,
    double? lon,
    double radiusKm = 200,
  }) async {
    final query = StringBuffer('?days=$days');
    if (lat != null && lon != null) {
      query.write('&lat=$lat&lon=$lon&radius_km=$radiusKm');
    }
    final res = await _client.get(
      Uri.parse('$baseUrl/api/earth/events$query'),
      headers: _authHeaders(),
    );
    final body = _decodeOrThrow(res, 'Could not load Earth events');
    return (body['items'] as List<dynamic>)
        .map((e) => EarthEvent.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  /// Counts and nearest event around a point. Describes reported events, not risk.
  Future<AreaAnalysis> analyseEarthArea({
    required double lat,
    required double lon,
    double radiusKm = 200,
    int days = 30,
  }) async {
    final res = await _client.get(
      Uri.parse('$baseUrl/api/earth/analysis?lat=$lat&lon=$lon'
          '&radius_km=$radiusKm&days=$days'),
      headers: _authHeaders(),
    );
    return AreaAnalysis.fromJson(_decodeOrThrow(res, 'Analysis failed'));
  }

  /// Observed counts, trend, forecast (predictions), scenarios and indicators.
  Future<AnalyticsReport> fetchAnalyticsReport({
    required String category,
    int weeks = 12,
  }) async {
    final res = await _client.get(
      Uri.parse('$baseUrl/api/analytics/report?category=$category&weeks=$weeks'),
      headers: _authHeaders(),
    );
    return AnalyticsReport.fromJson(_decodeOrThrow(res, 'Could not load the report'));
  }

  /// Start MFA enrolment. Returns the secret and an otpauth URI for the authenticator app.
  Future<Map<String, dynamic>> mfaSetup() async {
    final res = await _client.post(
      Uri.parse('$baseUrl/api/auth/mfa/setup'),
      headers: _authHeaders(),
    );
    return _decodeOrThrow(res, 'Could not start MFA setup');
  }

  /// Confirm MFA with a code from the authenticator app. MFA is then required at sign-in.
  Future<void> mfaEnable(String code) async {
    final res = await _client.post(
      Uri.parse('$baseUrl/api/auth/mfa/enable'),
      headers: {..._authHeaders(), 'Content-Type': 'application/json'},
      body: jsonEncode({'code': code}),
    );
    _decodeOrThrow(res, 'Could not enable MFA');
  }

  /// The signed-in account. The app uses the role to decide whether to show admin tools.
  Future<String> fetchRole() async {
    final res = await _client.get(
      Uri.parse('$baseUrl/api/auth/me'),
      headers: _authHeaders(),
    );
    final body = _decodeOrThrow(res, 'Could not load your account');
    return body['role'] as String;
  }

  /// Admin only. Every account, sorted by username.
  Future<List<AdminUser>> fetchUsers() async {
    final res = await _client.get(
      Uri.parse('$baseUrl/api/admin/users'),
      headers: _authHeaders(),
    );
    final list = _decodeListOrThrow(res, 'Could not load users');
    return list
        .map((e) => AdminUser.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  /// Admin only. Creates an account. The backend enforces the password rules (12+ characters).
  Future<AdminUser> createUser({
    required String username,
    required String password,
    required String role,
  }) async {
    final res = await _client.post(
      Uri.parse('$baseUrl/api/admin/users'),
      headers: {..._authHeaders(), 'Content-Type': 'application/json'},
      body: jsonEncode({'username': username, 'password': password, 'role': role}),
    );
    return AdminUser.fromJson(_decodeOrThrow(res, 'Could not create the user'));
  }

  /// Admin only. Change [role] and/or [isActive]. Pass only what should change.
  Future<AdminUser> updateUser(String username, {String? role, bool? isActive}) async {
    final res = await _client.patch(
      Uri.parse('$baseUrl/api/admin/users/$username'),
      headers: {..._authHeaders(), 'Content-Type': 'application/json'},
      body: jsonEncode({
        if (role != null) 'role': role,
        if (isActive != null) 'is_active': isActive,
      }),
    );
    return AdminUser.fromJson(_decodeOrThrow(res, 'Could not update the user'));
  }

  /// Same as _decodeOrThrow, for endpoints that return a JSON list.
  List<dynamic> _decodeListOrThrow(http.Response res, String fallback) {
    if (res.statusCode == 401) {
      _token = null;
      throw ApiException('Session expired. Please sign in again.');
    }
    if (res.statusCode != 200) {
      throw ApiException(_detail(res, fallback));
    }
    return jsonDecode(res.body) as List<dynamic>;
  }

  /// Sign out every other device. This device gets a fresh token and stays signed in.
  Future<void> revokeMySessions() async {
    final res = await _client.post(
      Uri.parse('$baseUrl/api/auth/sessions/revoke'),
      headers: _authHeaders(),
    );
    final body = _decodeOrThrow(res, 'Could not sign out other devices');
    _token = body['access_token'] as String;
  }

  /// Admin only. Signs the user out everywhere. They must sign in again.
  Future<void> revokeUserSessions(String username) async {
    final res = await _client.post(
      Uri.parse('$baseUrl/api/admin/users/$username/revoke-sessions'),
      headers: _authHeaders(),
    );
    _decodeOrThrow(res, 'Could not sign the user out');
  }

  /// Admin only. Returns a one-time code (valid 15 minutes) to pass to the user privately.
  Future<String> issueResetCode(String username) async {
    final res = await _client.post(
      Uri.parse('$baseUrl/api/admin/users/$username/reset-code'),
      headers: _authHeaders(),
    );
    return _decodeOrThrow(res, 'Could not create a reset code')['code'] as String;
  }

  /// Public. Uses the admin-issued code to set a new password. Signs out old sessions.
  Future<void> resetPassword({
    required String username,
    required String code,
    required String newPassword,
  }) async {
    final res = await _client.post(
      Uri.parse('$baseUrl/api/auth/password/reset'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'username': username, 'code': code, 'new_password': newPassword}),
    );
    _decodeOrThrow(res, 'Could not reset the password');
  }

  /// Public RSS headlines stored on the server, newest first.
  Future<List<NewsItem>> fetchNews({int limit = 50}) async {
    final res = await _client.get(
      Uri.parse('$baseUrl/api/news?limit=$limit'),
      headers: _authHeaders(),
    );
    final body = _decodeOrThrow(res, 'Could not load news');
    return (body['items'] as List<dynamic>)
        .map((e) => NewsItem.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  /// Analyst or admin. Fetches the feeds and returns counts per feed.
  Future<Map<String, dynamic>> syncNews() async {
    final res = await _client.post(
      Uri.parse('$baseUrl/api/news/sync'),
      headers: _authHeaders(),
    );
    return _decodeOrThrow(res, 'News sync failed');
  }

  /// Alerts and news that appeared after [since]. The app asks every minute.
  Future<NotificationSummary> fetchNotifications(DateTime since) async {
    final res = await _client.get(
      Uri.parse('$baseUrl/api/notifications?since=${since.toUtc().toIso8601String()}'),
      headers: _authHeaders(),
    );
    return NotificationSummary.fromJson(_decodeOrThrow(res, 'Could not load notifications'));
  }

  /// CSV text for [dataset]: documents, alerts, or audit (admin only).
  Future<String> exportCsv(String dataset) async {
    final res = await _client.get(
      Uri.parse('$baseUrl/api/exports/$dataset.csv'),
      headers: _authHeaders(),
    );
    if (res.statusCode == 401) {
      _token = null;
      throw ApiException('Session expired. Please sign in again.');
    }
    if (res.statusCode != 200) {
      throw ApiException(_detail(res, 'Could not export $dataset'));
    }
    return res.body;
  }

  void signOut() {
    _token = null;
  }

  Map<String, String> _authHeaders() {
    final token = _token;
    if (token == null) {
      throw ApiException('Not signed in');
    }
    return {'Authorization': 'Bearer $token'};
  }

  String _detail(http.Response res, String fallback) {
    try {
      final body = jsonDecode(res.body);
      if (body is Map && body['detail'] is String) {
        return body['detail'] as String;
      }
    } catch (_) {
      // Not JSON. Fall through to the generic message.
    }
    return '$fallback (HTTP ${res.statusCode})';
  }
}
