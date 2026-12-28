"""Tests never touch a real database: a temporary SQLite file, or the throwaway Postgres named in
KAAMYA_TEST_DATABASE_URL. Runs before the app is imported."""
import os
import tempfile

os.environ["KAAMYA_DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["KAAMYA_DATABASE_URL"] = os.environ.get("KAAMYA_TEST_DATABASE_URL", "")
for _k in [k for k in os.environ if k.startswith("KAAMYA_JYOTISH_") or k in ("KAAMYA_DATA_KEY", "KAAMYA_WEBHOOK_URL")]:
    del os.environ[_k]
