"""
Shrivo — restaurant POS / billing.
Data lives in SQLite (db_sqlite.py). Flask serves HTML + REST API.
"""
import os
from flask import Flask, send_from_directory, abort, request, jsonify

import db_sqlite as db

BASE = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.join(BASE, "templates")
STATIC = os.path.join(BASE, "static")

app = Flask(
    __name__,
    static_folder=STATIC,
    static_url_path="/static",
)

app.config["DEBUG"] = False
app.config["PROPAGATE_EXCEPTIONS"] = False

db.init_db()


def _html(name: str):
    path = os.path.join(TEMPLATES, name)
    if not os.path.isfile(path):
        abort(404)
    return send_from_directory(TEMPLATES, name)


@app.route("/")
def home():
    return _html("index.html")


@app.route("/login")
@app.route("/login.html")
def login():
    return _html("login.html")


@app.route("/console")
@app.route("/console.html")
def console():
    return _html("console.html")


@app.route("/billing")
@app.route("/billing.html")
def billing():
    return _html("billing.html")


@app.route("/accountant")
@app.route("/accountant.html")
def accountant():
    return _html("accountant.html")


@app.route("/users")
@app.route("/users.html")
def users():
    return _html("users.html")


@app.route("/terms")
@app.route("/privacy")
def legal_stub():
    return (
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>Shrivo</title>"
        "<style>body{font-family:system-ui;background:#101010;color:#f4f4f4;"
        "display:grid;place-items:center;min-height:100vh;margin:0}"
        "a{color:#8b7cff}</style></head><body>"
        "<div><h1>Coming soon</h1><p><a href='/login'>Back to sign in</a></p></div>"
        "</body></html>"
    ), 200, {"Content-Type": "text/html; charset=utf-8"}


@app.route("/helpline")
@app.route("/helpline.html")
def helpline():
    return _html("helpline.html")


@app.route("/favicon.ico")
def favicon():
    logo = os.path.join(STATIC, "assets", "logo.svg")
    if os.path.isfile(logo):
        return send_from_directory(os.path.join(STATIC, "assets"), "logo.svg")
    abort(404)


@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json(force=True, silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    user = db.get_user(email)
    if not user or not user.get("active"):
        return jsonify({"ok": False, "error": "Invalid credentials."}), 401
    if str(user.get("password")) != str(password):
        return jsonify({"ok": False, "error": "Invalid credentials."}), 401
    session = {
        "email": user["email"],
        "name": user.get("name"),
        "role": user.get("role"),
    }
    return jsonify({"ok": True, "user": session})


@app.route("/api/users", methods=["GET"])
def api_users():
    return jsonify(db.list_users())


@app.route("/api/users", methods=["POST"])
def api_users_create():
    data = request.get_json(force=True, silent=True) or {}
    return jsonify(db.create_user(
        data.get("email") or "",
        data.get("name") or "",
        data.get("password") or "",
        data.get("role") or "billing",
    ))


@app.route("/api/users/<email>", methods=["PATCH"])
def api_users_update(email):
    data = request.get_json(force=True, silent=True) or {}
    return jsonify(db.update_user(email, data))


@app.route("/api/users/<email>", methods=["DELETE"])
def api_users_delete(email):
    return jsonify(db.delete_user(email))


@app.route("/api/products", methods=["GET"])
def api_products():
    return jsonify(db.list_products())


@app.route("/api/products", methods=["POST"])
def api_products_save():
    data = request.get_json(force=True, silent=True) or {}
    return jsonify(db.save_product(data))


@app.route("/api/clients", methods=["GET"])
def api_clients():
    return jsonify(db.list_clients())


@app.route("/api/clients", methods=["POST"])
def api_clients_save():
    data = request.get_json(force=True, silent=True) or {}
    return jsonify(db.save_client(data))


@app.route("/api/invoices", methods=["GET"])
def api_invoices():
    limit = request.args.get("limit", 100, type=int)
    return jsonify(db.list_invoices(limit))


@app.route("/api/invoices", methods=["POST"])
def api_invoices_create():
    data = request.get_json(force=True, silent=True) or {}
    return jsonify(db.create_invoice(data))


@app.route("/api/table-layout", methods=["GET"])
def api_table_layout_get():
    return jsonify(db.get_table_layout())


@app.route("/api/table-layout", methods=["POST"])
def api_table_layout_save():
    data = request.get_json(force=True, silent=True) or {}
    return jsonify(db.save_table_layout(data))


@app.route("/api/open-tables", methods=["GET"])
def api_open_tables_get():
    return jsonify(db.get_open_tables())


@app.route("/api/open-tables", methods=["POST"])
def api_open_tables_save():
    data = request.get_json(force=True, silent=True) or {}
    return jsonify(db.save_open_tables(data))


@app.route("/api/waiter-call", methods=["POST"])
def api_waiter_call():
    data = request.get_json(force=True, silent=True) or {}
    return jsonify({"ok": True, "message": "Waiter call queued", "table": data.get("table")})


@app.errorhandler(404)
def not_found(_e):
    if request.path.startswith("/api/"):
        return jsonify({"ok": False, "error": "Not found"}), 404
    return _html("login.html"), 404


@app.errorhandler(500)
def server_error(_e):
    if request.path.startswith("/api/"):
        return jsonify({"ok": False, "error": "Server error"}), 500
    return (
        "<!DOCTYPE html><html><body style='font-family:system-ui;background:#101010;"
        "color:#f4f4f4;display:grid;place-items:center;min-height:100vh'>"
        "<div><h1>Something went wrong</h1><p><a href='/' style='color:#8b7cff'>Home</a></p></div>"
        "</body></html>"
    ), 500


if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=5000, use_reloader=False)
