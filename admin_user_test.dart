import 'package:flutter_test/flutter_test.dart';

import 'package:aegis_app/models/admin_user.dart';

void main() {
  test('AdminUser parses the admin API row', () {
    final u = AdminUser.fromJson({
      'username': 'ramson',
      'role': 'admin',
      'is_active': true,
      'mfa_enabled': false,
    });
    expect(u.username, 'ramson');
    expect(u.role, 'admin');
    expect(u.isActive, isTrue);
    expect(u.mfaEnabled, isFalse);
  });

  test('role list matches the backend roles', () {
    expect(kRoles, ['admin', 'analyst', 'viewer']);
  });
}
