import 'package:aegis_app/api/api_client.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('ApiException carries the server detail verbatim', () {
    // The login screen relies on this exact string to show the MFA field.
    final e = ApiException('mfa_required');
    expect(e.message, 'mfa_required');
    expect(e.toString(), 'mfa_required');
  });
}
