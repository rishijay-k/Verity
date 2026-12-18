import argparse
import json
import os
import secrets

import psycopg

from app.core.config import DATABASE_URL, ROOT
from app.governance.identity import key_hash

KEY_FILE = ROOT / "data" / "governance" / "demo-keys.json"
SUPPLIER = "demo/retrieval/supplier-agreement"
PROCUREMENT = "demo/procurement-policy"
SECURITY = "demo/retrieval/security-policy"
OWNERS = {
    SUPPLIER: "demo-a",
    PROCUREMENT: "demo-a",
    "demo/retrieval/disaster-recovery": "demo-a",
    "demo/retrieval/employee-travel": "demo-a",
    "demo/retrieval/cancellation-policy": "demo-a",
    SECURITY: "demo-b",
}
PRINCIPALS = {
    "demo-reader": ("demo-a", "reader"),
    "demo-admin": ("demo-a", "admin"),
    "other-reader": ("demo-b", "reader"),
}


def bootstrap():
    KEY_FILE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    created = False
    if KEY_FILE.exists():
        keys = json.loads(KEY_FILE.read_text())
    else:
        keys = {name: "vty_" + secrets.token_urlsafe(32) for name in PRINCIPALS}
        fd = os.open(KEY_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w") as handle:
            json.dump(keys, handle)
        created = True
    KEY_FILE.chmod(0o600)
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            for tenant in ("demo-a", "demo-b"):
                conn.execute(
                    "INSERT INTO verity.tenants VALUES (%s) ON CONFLICT DO NOTHING",
                    (tenant,),
                )
            for name, (tenant, role) in PRINCIPALS.items():
                digest = key_hash(keys[name])
                conn.execute(
                    """
                    INSERT INTO verity.principals
                        (principal_id, tenant_id, role, key_hash)
                    VALUES (%s, %s, %s, %s) ON CONFLICT (principal_id) DO NOTHING
                    """,
                    (name, tenant, role, digest),
                )
                stored = conn.execute(
                    """
                    SELECT tenant_id, role, key_hash, enabled
                    FROM verity.principals WHERE principal_id = %s
                    """,
                    (name,),
                ).fetchone()
                if stored != (tenant, role, digest, True):
                    raise RuntimeError("Existing demo principal differs from bootstrap")
            for source, tenant in OWNERS.items():
                conn.execute(
                    """
                    INSERT INTO verity.source_owners VALUES (%s, %s)
                    ON CONFLICT (source_key) DO NOTHING
                    """,
                    (source, tenant),
                )
                stored = conn.execute(
                    "SELECT tenant_id FROM verity.source_owners WHERE source_key = %s",
                    (source,),
                ).fetchone()
                if stored != (tenant,):
                    raise RuntimeError("Existing source owner differs from bootstrap")
            if created:
                for name, tenant, source in (
                    ("demo-reader", "demo-a", SUPPLIER),
                    ("demo-reader", "demo-a", PROCUREMENT),
                    ("other-reader", "demo-b", SECURITY),
                ):
                    conn.execute(
                        """
                        INSERT INTO verity.source_grants VALUES (%s, %s, %s)
                        ON CONFLICT DO NOTHING
                        """,
                        (name, tenant, source),
                    )
    except Exception:
        if created:
            KEY_FILE.unlink(missing_ok=True)
        raise
    print("PASS: Demo tenants and principals provisioned; keys not displayed")


def change_grant(action, principal, tenant, source):
    with psycopg.connect(DATABASE_URL) as conn:
        if action == "grant":
            conn.execute(
                """
                INSERT INTO verity.source_grants VALUES (%s, %s, %s)
                ON CONFLICT DO NOTHING
                """,
                (principal, tenant, source),
            )
        else:
            conn.execute(
                """
                DELETE FROM verity.source_grants
                WHERE principal_id = %s AND tenant_id = %s AND source_key = %s
                """,
                (principal, tenant, source),
            )
    print("PASS: Source grant updated")


def main():
    parser = argparse.ArgumentParser(description="Trusted local governance CLI")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("bootstrap")
    for action in ("grant", "revoke"):
        command = sub.add_parser(action)
        command.add_argument("principal")
        command.add_argument("tenant")
        command.add_argument("source")
    args = parser.parse_args()
    if args.action == "bootstrap":
        bootstrap()
    else:
        change_grant(args.action, args.principal, args.tenant, args.source)


if __name__ == "__main__":
    main()
