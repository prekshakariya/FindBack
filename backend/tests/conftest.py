"""Integration tests run against a real MySQL/MariaDB database that is rebuilt for every test.

The schema script is loaded into TEST_DB_NAME (default: findback_test), never into your main database.
"""
import os, sys
import mysql.connector
import pytest

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)

from dotenv import load_dotenv
load_dotenv(os.path.join(BACKEND, ".env"))
TEST_DB = os.getenv("TEST_DB_NAME", "findback_test")
os.environ["DB_NAME"] = TEST_DB
os.environ["FB_APP_KEY"] = "findback-demo-key-change-me-in-production"

import app as findback


def load_schema():
    sql = open(os.path.join(BACKEND, "database", "findback.sql"), encoding="utf-8").read()
    sql = sql.replace("CREATE DATABASE IF NOT EXISTS findback ", f"CREATE DATABASE IF NOT EXISTS {TEST_DB} ")
    sql = sql.replace("USE findback;", f"USE {TEST_DB};")
    cfg = {k: v for k, v in findback.DB_CONFIG.items() if k != "database"}
    con = mysql.connector.connect(**cfg)
    cur = con.cursor()
    cur.execute(f"DROP DATABASE IF EXISTS {TEST_DB}")
    sql = "\n".join(line for line in sql.splitlines() if not line.strip().startswith("--"))
    for statement in sql.split(";\n"):
        if statement.strip():
            cur.execute(statement)
    con.commit()
    cur.close()
    con.close()


class Client:
    """Small wrapper that handles the CSRF token the same way the web client does."""

    def __init__(self):
        self.http = findback.app.test_client()
        self.token = self.get("auth/me").get_json()["csrf"]

    def get(self, route, **params):
        return self.http.get("/api", query_string={"r": route, **params})

    def post(self, route, json=None, data=None):
        res = self.http.post("/api", query_string={"r": route}, json=json, data=data,
                             headers={"X-CSRF-Token": self.token})
        body = res.get_json()
        if body and body.get("csrf"):
            self.token = body["csrf"]
        return res

    def login(self, email, password="FindBack@123"):
        res = self.post("auth/login", json={"email": email, "password": password})
        assert res.status_code == 200, res.get_json()
        return self


@pytest.fixture
def fresh_db():
    load_schema()
    yield findback


@pytest.fixture
def owner(fresh_db):
    return Client().login("preksha@example.com")


@pytest.fixture
def finder(fresh_db):
    return Client().login("prem@example.com")


@pytest.fixture
def admin(fresh_db):
    return Client().login("admin@findback.in", "FindBack@Admin123")


@pytest.fixture
def anon(fresh_db):
    return Client()
