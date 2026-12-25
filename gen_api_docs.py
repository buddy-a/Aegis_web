"""Write docs/API.md from the app's OpenAPI schema, so the docs never drift from the code.

Run from the backend folder:  python scripts/gen_api_docs.py
"""
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
os.environ.setdefault("DATABASE_URL", "sqlite:///./docs_gen.db")
os.environ.setdefault("JWT_SECRET", "docs-generation-only-secret-0123456789abcdef")

from app.main import app  # noqa: E402

OUT = BACKEND.parent / "docs" / "API.md"


def _body_fields(op: dict, schemas: dict) -> str:
    body = op.get("requestBody", {}).get("content", {})
    ref = None
    for media in body.values():
        ref = media.get("schema", {}).get("$ref")
        if ref:
            break
    if not ref:
        return "-"
    name = ref.split("/")[-1]
    props = schemas.get(name, {}).get("properties", {})
    return ", ".join(props) if props else name


def main() -> None:
    spec = app.openapi()
    schemas = spec.get("components", {}).get("schemas", {})
    lines = [
        f"# PROJECT AEGIS API {spec['info']['version']}",
        "",
        "Generated from the code by `backend/scripts/gen_api_docs.py`. Do not edit by hand.",
        "The live, interactive version is at `/docs` on a running server.",
        "",
        "## Sign-in",
        "",
        "Send `Authorization: Bearer <token>` on every call except register, login, and",
        "password reset. Get a token from `POST /api/auth/login`.",
        "",
        "## Roles",
        "",
        "- `viewer`: read-only.",
        "- `analyst`: viewer rights, plus uploads, log imports, vault writes, and the earth sync.",
        "- `admin`: everything, plus user management and session control.",
        "",
        "## Endpoints",
        "",
        "| Method | Path | Summary | Body fields |",
        "|---|---|---|---|",
    ]
    for path in sorted(spec["paths"]):
        for method, op in spec["paths"][path].items():
            summary = op.get("summary") or op.get("operationId", "")
            lines.append(
                f"| {method.upper()} | `{path}` | {summary} | {_body_fields(op, schemas)} |"
            )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
