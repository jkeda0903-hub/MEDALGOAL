import os
from functools import wraps

from flask import Flask, jsonify, redirect, render_template, request, send_file, session, url_for

import excel_sync as x

app = Flask(__name__)
app.secret_key = os.environ.get("SPORTSCLUB_SECRET_KEY", "change-this-secret-key")
ADMIN_PASSWORD = os.environ.get("SPORTSCLUB_ADMIN_PASSWORD", "202619")


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("admin_login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


@app.route("/")
def index():
    return render_template(
        "index.html",
        sports=x.SPORTS,
        divisions=x.DIVISIONS,
        ranks=list(x.RANKS.keys()),
    )


@app.route("/api/submit", methods=["POST"])
def api_submit():
    data = request.get_json(silent=True) or {}
    sport = (data.get("sport") or "").strip()
    division = (data.get("division") or "").strip()
    rank = (data.get("rank") or "").strip()
    school_name = (data.get("school_name") or "").strip()
    submitted_by = (data.get("submitted_by") or "").strip()

    try:
        x.get_row(sport, division)
        x.get_col(rank)
    except x.ValidationError as e:
        return jsonify({"ok": False, "error": str(e)}), 400

    if not school_name:
        return jsonify({"ok": False, "error": "학교명을 입력해주세요."}), 400

    try:
        entry, synced, warning = x.submit(sport, division, rank, school_name, submitted_by)
    except x.ValidationError as e:
        return jsonify({"ok": False, "error": str(e)}), 400

    return jsonify({"ok": True, "synced": synced, "warning": warning, "entry": entry})


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    error = None
    if request.method == "POST":
        password = request.form.get("password", "")
        if password == ADMIN_PASSWORD:
            session["is_admin"] = True
            next_url = request.args.get("next") or url_for("admin")
            return redirect(next_url)
        error = "비밀번호가 올바르지 않습니다."
    return render_template("login.html", error=error)


@app.route("/admin/logout")
def admin_logout():
    session.pop("is_admin", None)
    return redirect(url_for("admin_login"))


@app.route("/admin")
@admin_required
def admin():
    table = x.read_excel_table()
    pending = x.get_pending()
    status = x.excel_file_status()
    return render_template(
        "admin.html",
        table=table,
        pending=pending,
        status=status,
        ranks=list(x.RANKS.keys()),
    )


@app.route("/admin/sync", methods=["POST"])
@admin_required
def admin_sync():
    result = x.sync_pending_to_excel()
    return jsonify({"ok": True, **result})


@app.route("/admin/download")
@admin_required
def admin_download():
    if not os.path.exists(x.EXCEL_PATH):
        return "엑셀 파일을 찾을 수 없습니다.", 404
    return send_file(x.EXCEL_PATH, as_attachment=True, download_name=os.path.basename(x.EXCEL_PATH))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050, debug=True)
