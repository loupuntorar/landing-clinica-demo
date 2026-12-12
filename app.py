import sqlite3
import random
from functools import wraps
from flask import Flask, render_template, request, jsonify, redirect, url_for, session

app = Flask(__name__)
app.secret_key = "clave-secreta-clinica-staclara"


def get_db():
    conn = sqlite3.connect("clinica.db")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS doctores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            correo TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            especialidad TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS citas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            folio TEXT UNIQUE NOT NULL,
            paciente_nombre TEXT NOT NULL,
            paciente_telefono TEXT NOT NULL,
            referencia_pago TEXT,
            servicio TEXT NOT NULL,
            doctor TEXT NOT NULL,
            fecha TEXT NOT NULL,
            hora TEXT NOT NULL,
            estatus TEXT DEFAULT 'pendiente_pago'
        )
    """)

    # Doctor de prueba precargado si la base está vacía
    existe = conn.execute(
        "SELECT id FROM doctores WHERE correo = ?",
        ("dr.ejemplo@santaclara.com",)
    ).fetchone()

    if not existe:
        conn.execute("""
            INSERT INTO doctores (nombre, correo, password, especialidad)
            VALUES (?, ?, ?, ?)
        """, ("Dr. Alejandro Morales", "dr.ejemplo@santaclara.com", "123456", "Odontología General"))

    conn.commit()
    conn.close()


init_db()


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "doctor_id" not in session:
            return redirect(url_for("login_doctor"))
        return f(*args, **kwargs)
    return decorated


# --- RUTAS DE NAVEGACIÓN (Vistas HTML) ---
@app.route("/")
@app.route("/index.html")
def index():
    return render_template("index.html")


@app.route("/agendar")
@app.route("/agendar.html")
def agendar():
    return render_template("agendar.html")


@app.route("/login-doctor", methods=["GET", "POST"])
@app.route("/login-doctor.html", methods=["GET", "POST"])
@app.route("/login/doctor", methods=["GET", "POST"])
def login_doctor():
    error = None
    if request.method == "POST":
        correo = request.form.get("correo", "").strip()
        password = request.form.get("password", "").strip()

        conn = get_db()
        doc = conn.execute(
            "SELECT * FROM doctores WHERE correo = ? AND password = ?",
            (correo, password)
        ).fetchone()
        conn.close()

        if doc:
            session["doctor_id"] = doc["id"]
            session["doctor_nombre"] = doc["nombre"]
            return redirect(url_for("dashboard_doctor"))
        else:
            error = "Correo o contraseña incorrectos."

    return render_template("login-doctor.html", error=error)


@app.route("/login-admin", methods=["GET", "POST"])
@app.route("/login/admin", methods=["GET", "POST"])
def login_admin():
    # Para el MVP redirige al mismo portal de acceso
    return redirect(url_for("login_doctor"))


@app.route("/dashboard")
@login_required
def dashboard_doctor():
    conn = get_db()
    citas = conn.execute("SELECT * FROM citas ORDER BY fecha ASC, hora ASC").fetchall()
    conn.close()
    return render_template(
        "dashboard-doctor.html",
        doctor_nombre=session.get("doctor_nombre"),
        citas=[dict(c) for c in citas]
    )


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login_doctor"))


# --- RUTAS DE API (JSON para agendar y gestionar citas) ---
@app.route("/api/citas", methods=["POST"])
def crear_cita():
    data = request.json
    folio = f"SC-{random.randint(1000, 9999)}"

    conn = get_db()
    conn.execute("""
        INSERT INTO citas (folio, paciente_nombre, paciente_telefono, referencia_pago, servicio, doctor, fecha, hora, estatus)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pendiente_pago')
    """, (
        folio,
        data["nombre"],
        data["telefono"],
        data.get("referencia", ""),
        data["servicio"],
        data["doctor"],
        data["fecha"],
        data["hora"]
    ))
    conn.commit()
    conn.close()
    return jsonify({"folio": folio, "status": "ok"})


@app.route("/api/citas/estatus", methods=["POST"])
@login_required
def actualizar_estatus():
    data = request.json
    conn = get_db()
    conn.execute(
        "UPDATE citas SET estatus = ? WHERE folio = ?",
        (data["estatus"], data["folio"])
    )
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(debug=True, port=5000)