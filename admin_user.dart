/// One account as the admin API returns it. Never contains passwords or MFA secrets.
class AdminUser {
  const AdminUser({
    required this.username,
    required this.role,
    required this.isActive,
    required this.mfaEnabled,
  });

  final String username;
  final String role;
  final bool isActive;
  final bool mfaEnabled;

  factory AdminUser.fromJson(Map<String, dynamic> json) {
    return AdminUser(
      username: json['username'] as String,
      role: json['role'] as String,
      isActive: json['is_active'] as bool,
      mfaEnabled: json['mfa_enabled'] as bool,
    );
  }
}

/// Roles the backend accepts. Keep in sync with the Literal in routers/admin.py.
const List<String> kRoles = ['admin', 'analyst', 'viewer'];
