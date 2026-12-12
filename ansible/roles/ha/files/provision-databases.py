#!/usr/bin/python3
from contextlib import closing
from pathlib import Path

import psycopg2
from psycopg2 import sql


credentials = {
    "forgejo": "db_password",
    "juicefs": "juicefs_db_password",
    "grafana": "grafana_db_password",
}
with closing(psycopg2.connect(dbname="postgres", connect_timeout=5, options="-c statement_timeout=15000")) as connection:
    connection.autocommit = True
    with connection.cursor() as cursor:
        cursor.execute("SET log_min_error_statement = panic")
        for name, filename in credentials.items():
            cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (name,))
            if cursor.fetchone() is None:
                password = (Path("/run/bdz-ha") / filename).read_text().strip()
                cursor.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD %s").format(sql.Identifier(name)), (password,))
                print(f"created role {name}")

            cursor.execute("SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname = %s", (name,))
            owner = cursor.fetchone()
            if owner is None:
                cursor.execute(sql.SQL("CREATE DATABASE {} OWNER {}").format(sql.Identifier(name), sql.Identifier(name)))
                print(f"created database {name}")
            elif owner != (name,):
                raise RuntimeError(f"Unexpected owner for {name}")

            cursor.execute(
                "SELECT EXISTS (SELECT 1 FROM pg_database, LATERAL aclexplode(coalesce(datacl, acldefault('d', datdba))) "
                "WHERE datname = %s AND grantee = 0 AND privilege_type = 'CONNECT')",
                (name,),
            )
            if cursor.fetchone()[0]:
                cursor.execute(sql.SQL("REVOKE CONNECT ON DATABASE {} FROM PUBLIC").format(sql.Identifier(name)))
                print(f"restricted access to {name}")
