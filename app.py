"""Advik Interior: website, enquiry API and admin panel. Uses only Python's standard library.

Local:    python app.py          (or double-click start.bat)
Password: python app.py --set-password
Hosting:  any WSGI host with permanent storage and HTTPS; entry point is `application`.
"""
import getpass, hashlib, hmac, json, mimetypes, os, re, secrets, sqlite3, sys, time
from contextlib import closing
from http.cookies import SimpleCookie
from pathlib import Path
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer, make_server

BASE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("ADVIK_DATA", BASE / "data"))
PAGES = {"/": "public/index.html", "/admin": "admin.html"}
STATUSES = ("New", "Contacted", "Done")
SESSION_SECONDS = 12 * 3600


def db():
    DATA.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DATA / "advik.db", timeout=10)
    con.row_factory = sqlite3.Row
    con.executescript("""
        CREATE TABLE IF NOT EXISTS enquiries(id INTEGER PRIMARY KEY, created INTEGER, name TEXT,
            phone TEXT, service TEXT, message TEXT, status TEXT DEFAULT 'New');
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, expires INTEGER);
        CREATE TABLE IF NOT EXISTS hits(kind TEXT, ip TEXT, at INTEGER);
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
    """)
    return con


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600_000).hex()


def set_password(password):
    salt = secrets.token_hex(16)
    with closing(db()) as con, con:
        con.execute("REPLACE INTO settings VALUES('password', ?)", (salt + ":" + hash_password(password, salt),))
        con.execute("DELETE FROM sessions")


def saved_password(con):
    row = con.execute("SELECT value FROM settings WHERE key='password'").fetchone()
    return row["value"] if row else None


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def limited(con, kind, ip, limit, seconds):
    now = int(time.time())
    con.execute("DELETE FROM hits WHERE at < ?", (now - 3600,))
    n = con.execute("SELECT COUNT(*) FROM hits WHERE kind=? AND ip=? AND at>?", (kind, ip, now - seconds)).fetchone()[0]
    return n >= limit


def hit(con, kind, ip):
    con.execute("INSERT INTO hits VALUES(?,?,?)", (kind, ip, int(time.time())))


def read_json(env):
    # Requiring JSON also stops other sites from posting plain HTML forms here.
    if env.get("CONTENT_TYPE", "").split(";")[0].strip() != "application/json":
        return None
    try:
        size = int(env.get("CONTENT_LENGTH") or 0)
        if not 0 < size <= 20_000:
            return None
        body = json.loads(env["wsgi.input"].read(size))
        return body if isinstance(body, dict) else None
    except ValueError:
        return None


def api(env, path, method, con):
    """Returns (status, data, cookie)."""
    ip, now = env.get("REMOTE_ADDR", ""), int(time.time())
    body = read_json(env) if method == "POST" else {}
    if body is None:
        return "400 Bad Request", {"error": "Invalid request"}, None

    if (path, method) == ("/api/enquiry", "POST"):
        if body.get("website"):  # hidden field that only bots fill in
            return "200 OK", {"ok": True}, None
        limits = {"name": 80, "phone": 20, "service": 60, "message": 1000}
        v = {k: str(body.get(k) or "").strip()[:n] for k, n in limits.items()}
        if not v["name"] or not re.fullmatch(r"[+0-9 \-]+", v["phone"]) or len(re.sub(r"\D", "", v["phone"])) < 10:
            return "400 Bad Request", {"error": "Name and a valid phone number are required"}, None
        if limited(con, "enquiry", ip, 30, 3600):
            return "429 Too Many Requests", {"error": "Please try again later"}, None
        hit(con, "enquiry", ip)
        con.execute("INSERT INTO enquiries(created,name,phone,service,message) VALUES(?,?,?,?,?)",
                    (now, v["name"], v["phone"], v["service"], v["message"]))
        return "200 OK", {"ok": True}, None

    secure = env.get("wsgi.url_scheme") == "https" or env.get("HTTP_X_FORWARDED_PROTO") == "https"
    cookie_end = "; Path=/; HttpOnly; SameSite=Strict" + ("; Secure" if secure else "")

    if (path, method) == ("/api/login", "POST"):
        if limited(con, "login", ip, 8, 900):
            return "429 Too Many Requests", {"error": "Too many attempts. Try again in 15 minutes."}, None
        saved = saved_password(con)
        if not saved:
            return "403 Forbidden", {"error": "Admin password is not set. Run: python app.py --set-password"}, None
        salt, expected = saved.split(":")
        if not hmac.compare_digest(hash_password(str(body.get("password", "")), salt), expected):
            hit(con, "login", ip)
            return "401 Unauthorized", {"error": "Wrong password"}, None
        token = secrets.token_urlsafe(32)
        con.execute("DELETE FROM sessions WHERE expires < ?", (now,))
        con.execute("INSERT INTO sessions VALUES(?,?)", (digest(token), now + SESSION_SECONDS))
        return "200 OK", {"ok": True}, f"session={token}; Max-Age={SESSION_SECONDS}{cookie_end}"

    # Everything below needs a signed-in admin.
    morsel = SimpleCookie(env.get("HTTP_COOKIE", "")).get("session")
    token = digest(morsel.value) if morsel else ""
    if not con.execute("SELECT 1 FROM sessions WHERE token=? AND expires>?", (token, now)).fetchone():
        return "401 Unauthorized", {"error": "Please log in"}, None

    if (path, method) == ("/api/enquiries", "GET"):
        rows = con.execute("SELECT * FROM enquiries ORDER BY id DESC").fetchall()
        return "200 OK", [dict(r) for r in rows], None
    if (path, method) == ("/api/status", "POST") and body.get("status") in STATUSES and isinstance(body.get("id"), int):
        con.execute("UPDATE enquiries SET status=? WHERE id=?", (body["status"], body["id"]))
        return "200 OK", {"ok": True}, None
    if (path, method) == ("/api/delete", "POST") and isinstance(body.get("id"), int):
        con.execute("DELETE FROM enquiries WHERE id=?", (body["id"],))
        return "200 OK", {"ok": True}, None
    if (path, method) == ("/api/logout", "POST"):
        con.execute("DELETE FROM sessions WHERE token=?", (token,))
        return "200 OK", {"ok": True}, "session=; Max-Age=0" + cookie_end
    return "404 Not Found", {"error": "Not found"}, None


def application(env, start_response):
    path, method = env.get("PATH_INFO", "/"), env["REQUEST_METHOD"]
    headers = [("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY")]

    if path.startswith("/api/"):
        with closing(db()) as con, con:
            status, data, cookie = api(env, path, method, con)
        out = json.dumps(data).encode()
        headers += [("Content-Type", "application/json"), ("Cache-Control", "no-store")]
        if cookie:
            headers.append(("Set-Cookie", cookie))
    else:
        # Only the two pages and image files in public/photos/ are public; never data/ or this file.
        file = BASE / PAGES[path] if path in PAGES else None
        photo = re.fullmatch(r"/photos/([\w\-]+\.(?:jpg|jpeg|png|webp))", path, re.I)
        if photo:
            file = BASE / "public" / "photos" / photo[1]
        if file and file.is_file():
            status, out = "200 OK", file.read_bytes()
            if path == "/":
                out = out.replace(b'data-server="no"', b'data-server="yes"', 1)
            kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
            headers.append(("Content-Type", kind + ("; charset=utf-8" if kind == "text/html" else "")))
        else:
            status, out = "404 Not Found", b"Page not found"
            headers.append(("Content-Type", "text/plain"))

    start_response(status, headers + [("Content-Length", str(len(out)))])
    return [out]


class Server(ThreadingMixIn, WSGIServer):
    daemon_threads = True


def main():
    with closing(db()) as con:
        has_password = saved_password(con) is not None
    if "--set-password" in sys.argv or not has_password:
        print("Choose an admin password (at least 10 characters). It stays hidden while you type.")
        while True:
            password = getpass.getpass("Password: ")
            if len(password) < 10:
                print("Too short. Use at least 10 characters.")
            elif password != getpass.getpass("Repeat password: "):
                print("The passwords do not match. Try again.")
            else:
                break
        set_password(password)
        print("Password saved.")
        if "--set-password" in sys.argv:
            return
    port = int(os.environ.get("PORT", 8000))
    print(f"Website: http://127.0.0.1:{port}\nAdmin:   http://127.0.0.1:{port}/admin\nPress Ctrl+C to stop.", flush=True)
    make_server("127.0.0.1", port, application, server_class=Server).serve_forever()


if __name__ == "__main__":
    main()
