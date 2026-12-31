"""Local teaching installation. All Streamlit entry points pass this gate."""
import hashlib
import hmac
import re
import secrets
import time
from database.db_manager import get_connection


def accounts():
    db = get_connection()
    db.execute("""CREATE TABLE IF NOT EXISTS accounts(
        login TEXT PRIMARY KEY, salt BLOB NOT NULL, digest BLOB NOT NULL,
        role TEXT NOT NULL, enabled INTEGER DEFAULT 1, failures INTEGER DEFAULT 0,
        retry REAL DEFAULT 0, generation INTEGER DEFAULT 0)""")
    return db


def derive(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000)


def create(login, password, role):
    login = login.strip().lower()
    if not re.fullmatch("[a-z0-9_.-]{3,40}", login) or not 12 <= len(password) <= 128:
        raise ValueError("Use a 3–40 character username and a 12–128 character password.")
    if role not in ("Administrator", "Coordinator", "Observer"):
        raise ValueError("Unknown role")
    salt = secrets.token_bytes(16)
    db = accounts()
    with db:
        db.execute("INSERT INTO accounts(login,salt,digest,role) VALUES (?,?,?,?)",
                   (login,salt,derive(password,salt),role))


def authenticate(login, password):
    db = accounts()
    login = login.lower().strip()
    row = db.execute("SELECT * FROM accounts WHERE login=?", (login,)).fetchone()
    digest = derive(password, row["salt"] if row else bytes(16))
    if not row or not row["enabled"] or row["retry"] > time.time():
        return None
    with db:
        if not hmac.compare_digest(row["digest"], digest):
            db.execute("""UPDATE accounts SET failures=failures+1,
                      retry=CASE WHEN failures>=4 THEN ? ELSE 0 END WHERE login=?""",
                       (time.time()+60,login))
            return None
        db.execute("UPDATE accounts SET failures=0,retry=0 WHERE login=?", (login,))
    return login,row["generation"]


def gate():
    import streamlit as st
    db = accounts()
    state = st.session_state
    if not db.execute("SELECT 1 FROM accounts LIMIT 1").fetchone():
        st.title("Disaster assessment")
        st.info("First launch · Run python start.py from the project folder to register the administrator.")
        st.stop()
    if "identity" in state:
        row = db.execute("SELECT * FROM accounts WHERE login=? AND generation=? AND enabled=1",state.identity).fetchone()
        if row is None or time.time()-state.last_seen > 1800:
            state.clear()
            st.rerun()
        state.last_seen = time.time()
        st.sidebar.caption(f"{row['login']} · {row['role']}")
        if st.sidebar.button("Sign out"):
            state.clear()
            st.rerun()
        return row["role"]
    _, mid, _ = st.columns([1,2,1])
    with mid:
        st.title("Disaster assessment")
        st.caption("India · Incident review and response planning")
        with st.form("login", clear_on_submit=True):
            login = st.text_input("Username", max_chars=40)
            pw = st.text_input("Password",type="password",max_chars=128)
            if st.form_submit_button("Sign in",type="primary",use_container_width=True):
                identity = authenticate(login,pw)
                if identity:
                    state.identity, state.last_seen = identity,time.time()
                    st.rerun()
                st.error("Sign-in failed. After five unsuccessful attempts wait one minute.")
    st.stop()


def manage():
    import sqlite3
    import streamlit as st
    db = accounts()
    st.title("Team access")
    st.caption("Coordinators can edit incidents. Observers see aggregate counts only. All incidents share the same team.")
    with st.form("invite",clear_on_submit=True):
        name = st.text_input("Username")
        password = st.text_input("Password (12 or more characters)",type="password")
        role = st.selectbox("Role", ["Observer","Coordinator"])
        if st.form_submit_button("Create account"):
            try:
                create(name,password,role)
                st.success("Account created")
            except (ValueError, sqlite3.IntegrityError):
                st.error("Check username, uniqueness and password length.")
    for row in db.execute("SELECT login,role,enabled FROM accounts WHERE role!='Administrator'").fetchall():
        a,b=st.columns(2)
        a.text(f"{row['login']} · {row['role']}")
        if b.button("Disable" if row["enabled"] else "Enable",key="toggle_"+row["login"]):
            with db:
                db.execute("UPDATE accounts SET enabled=1-enabled,generation=generation+1 WHERE login=?", (row["login"],))
            st.rerun()


def observer():
    import streamlit as st
    st.title("Incident summary")
    st.caption("Read-only · Includes training incidents")
    for row in accounts().execute("""SELECT disaster_type, disaster_status, count(*) AS total
            FROM disaster_events GROUP BY disaster_type, disaster_status"""):
        st.write(f"{row['disaster_type']} · {row['disaster_status']} · {row['total']}")
