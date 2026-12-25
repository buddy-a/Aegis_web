import 'package:flutter_test/flutter_test.dart';

import 'package:aegis_app/models/admin_user.dart';

void main() {
  test('AdminUser reads inactive accounts too', () {
    final u = AdminUser.fromJson({
      'username': 'viewer1',
      'role': 'viewer',
      'is_active': false,
      'mfa_enabled': true,
    });
    expect(u.isActive, isFalse);
    expect(u.mfaEnabled, isTrue);
  });
}
