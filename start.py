"""Start a local-only classroom instance."""
import getpass
import subprocess
import sys
from pathlib import Path
from dashboard.access import accounts, create
from database.db_manager import initialize_database

if __name__ == "__main__":
    initialize_database()
    if not accounts().execute("SELECT 1 FROM accounts LIMIT 1").fetchone():
        print("Set up the local administrator. Username: admin")
        while True:
            pw = getpass.getpass("Password (12 to 128 characters): ")
            if 12 <= len(pw) <= 128 and pw == getpass.getpass("Repeat password: "):
                create("admin",pw,"Administrator")
                break
            print("Check the length and repeat the same password.")
    sys.exit(subprocess.call([sys.executable,"-m","streamlit","run","app.py","--server.address=127.0.0.1"],
                             cwd=Path(__file__).resolve().parent))
