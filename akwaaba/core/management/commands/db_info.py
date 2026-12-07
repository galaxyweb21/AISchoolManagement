"""Show which database the app is using and whether it can connect:  python manage.py db_info"""
import sqlite3

from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = "Print the active database engine, server version and connection status."

    def handle(self, *a, **k):
        s = connection.settings_dict
        self.stdout.write(f"Engine : {connection.vendor}  ({s['ENGINE']})")
        self.stdout.write(f"Name   : {s['NAME']}")
        if connection.vendor != "sqlite":
            self.stdout.write(f"Host   : {s.get('HOST') or 'localhost'}:{s.get('PORT') or 'default'}   User: {s.get('USER')}")
        try:
            with connection.cursor() as c:
                c.execute("SELECT 1")
            if connection.vendor == "postgresql":
                self.stdout.write(f"Server : PostgreSQL {connection.pg_version}")
            elif connection.vendor == "mysql":
                self.stdout.write(f"Server : {'MariaDB' if connection.mysql_is_mariadb else 'MySQL'} {'.'.join(map(str, connection.mysql_version))}")
            else:
                self.stdout.write(f"Server : SQLite {sqlite3.sqlite_version}  (fine for trials; use PostgreSQL or MySQL for production)")
            self.stdout.write(self.style.SUCCESS("Connection OK"))
        except Exception as exc:
            self.stdout.write(self.style.ERROR(f"Cannot connect: {exc}"))
            self.stdout.write("Check DB_ENGINE / DB_NAME / DB_USER / DB_PASSWORD / DB_HOST / DB_PORT (or DATABASE_URL) in your .env file.")
