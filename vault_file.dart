/// Models for /api/vault. Field names follow the backend JSON.

class VaultFile {
  const VaultFile({
    required this.id,
    required this.filename,
    required this.category,
    required this.sizeBytes,
    required this.owner,
    required this.isOwner,
    required this.sharedWith,
    required this.createdAt,
  });

  final int id;
  final String filename;
  final String category;
  final int sizeBytes;
  final String owner;
  final bool isOwner;
  final List<String> sharedWith;
  final DateTime createdAt;

  factory VaultFile.fromJson(Map<String, dynamic> json) {
    return VaultFile(
      id: json['id'] as int,
      filename: json['filename'] as String,
      category: json['category'] as String,
      sizeBytes: json['size_bytes'] as int,
      owner: json['owner'] as String,
      isOwner: json['is_owner'] as bool,
      sharedWith: (json['shared_with'] as List<dynamic>).cast<String>(),
      createdAt: DateTime.parse(json['created_at'] as String),
    );
  }
}

class VaultAuditEntry {
  const VaultAuditEntry({required this.actor, required this.action, required this.createdAt});

  final String actor;
  final String action;
  final DateTime createdAt;

  factory VaultAuditEntry.fromJson(Map<String, dynamic> json) {
    return VaultAuditEntry(
      actor: json['actor'] as String,
      action: json['action'] as String,
      createdAt: DateTime.parse(json['created_at'] as String),
    );
  }
}
