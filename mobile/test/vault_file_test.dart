import 'package:aegis_app/models/vault_file.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('parses a vault file and its audit entry', () {
    final f = VaultFile.fromJson({
      'id': 4,
      'filename': 'notes.txt',
      'category': 'reports',
      'size_bytes': 42,
      'owner': 'ramson',
      'is_owner': true,
      'shared_with': ['buddy2'],
      'created_at': '2026-12-04T10:00:00Z',
    });
    expect(f.isOwner, isTrue);
    expect(f.sharedWith.single, 'buddy2');
    expect(f.createdAt.isUtc, isTrue);

    final a = VaultAuditEntry.fromJson({
      'actor': 'ramson',
      'action': 'upload',
      'created_at': '2026-12-04T10:00:00Z',
    });
    expect(a.action, 'upload');
  });
}
