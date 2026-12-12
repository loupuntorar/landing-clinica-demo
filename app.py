import sqlite3
import random
from functools import wraps
from flask import Flask, render_template, request, jsonify, redirect, url_for, session

app = Flask(__name__)
app.secret_key = "clave-secreta-clinica-staclara"

ADMIN_CORREO = "admin@santaclara.com"
ADMIN_PASS = "admin123"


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
            especialidad TEXT NOT NULL,
            cedula TEXT DEFAULT 'En trámite',
            foto_url TEXT DEFAULT ''
        )
    """)

    # Migración segura por si clinica.db ya existía sin cedula o foto_url
    columnas = [row["name"] for row in conn.execute("PRAGMA table_info(doctores)").fetchall()]
    if "cedula" not in columnas:
        conn.execute("ALTER TABLE doctores ADD COLUMN cedula TEXT DEFAULT 'En trámite'")
    if "foto_url" not in columnas:
        conn.execute("ALTER TABLE doctores ADD COLUMN foto_url TEXT DEFAULT ''")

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

    existe = conn.execute(
        "SELECT id FROM doctores WHERE correo = ?",
        ("dr.ejemplo@santaclara.com",)
    ).fetchone()

    if not existe:
        conn.execute("""
            INSERT INTO doctores (nombre, correo, password, especialidad, cedula, foto_url)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            "Dr. Alejandro Morales",
            "dr.ejemplo@santaclara.com",
            "123456",
            "Odontología General y Estética",
            "12345678",
            "https://images.unsplash.com/photo-1622253692010-333f2da6031d?auto=format&fit=crop&q=80&w=300"
        ))

    conn.commit()
    conn.close()


init_db()


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "doctor_id" not in session and not session.get("is_admin"):
            return redirect(url_for("login_doctor"))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("login_admin"))
        return f(*args, **kwargs)
    return decorated


# --- RUTAS PÚBLICAS (Sincronizadas con SQLite) ---
@app.route("/")
@app.route("/index.html")
def index():
    conn = get_db()
    doctores = conn.execute("SELECT id, nombre, especialidad, cedula, foto_url FROM doctores ORDER BY id ASC").fetchall()
    conn.close()
    return render_template("index.html", doctores=[dict(d) for d in doctores])


@app.route("/agendar")
@app.route("/agendar.html")
def agendar():
    conn = get_db()
    doctores = conn.execute("SELECT id, nombre, especialidad, cedula, foto_url FROM doctores ORDER BY id ASC").fetchall()
    conn.close()
    return render_template("agendar.html", doctores=[dict(d) for d in doctores])


@app.route("/mi-cita")
def mi_cita():
    return render_template("mi-cita.html")


# --- RUTAS DOCTOR ---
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


# --- RUTAS ADMINISTRADOR ---
@app.route("/login-admin", methods=["GET", "POST"])
@app.route("/login/admin", methods=["GET", "POST"])
def login_admin():
    error = None
    if request.method == "POST":
        correo = request.form.get("correo", "").strip()
        password = request.form.get("password", "").strip()

        if correo == ADMIN_CORREO and password == ADMIN_PASS:
            session["is_admin"] = True
            session["admin_nombre"] = "Dirección General"
            return redirect(url_for("dashboard_admin"))
        else:
            error = "Credenciales administrativas incorrectas."

    return render_template("login-admin.html", error=error)


@app.route("/dashboard-admin")
@admin_required
def dashboard_admin():
    conn = get_db()
    citas = conn.execute("SELECT * FROM citas ORDER BY fecha ASC, hora ASC").fetchall()
    doctores = conn.execute("SELECT * FROM doctores ORDER BY id ASC").fetchall()
    conn.close()
    return render_template(
        "dashboard-admin.html",
        admin_nombre=session.get("admin_nombre"),
        citas=[dict(c) for c in citas],
        doctores=[dict(d) for d in doctores]
    )


@app.route("/admin/doctores", methods=["POST"])
@admin_required
def agregar_doctor():
    nombre = request.form.get("nombre", "").strip()
    especialidad = request.form.get("especialidad", "").strip()
    cedula = request.form.get("cedula", "").strip() or "En trámite"
    foto_url = request.form.get("foto_url", "").strip()
    correo = request.form.get("correo", "").strip()
    password = request.form.get("password", "").strip()

    if nombre and correo and password:
        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO doctores (nombre, correo, password, especialidad, cedula, foto_url) VALUES (?, ?, ?, ?, ?, ?)",
                (nombre, correo, password, especialidad, cedula, foto_url)
            )
            conn.commit()
        except sqlite3.IntegrityError:
            pass
        finally:
            conn.close()

    return redirect(url_for("dashboard_admin"))


@app.route("/admin/doctores/editar/<int:doc_id>", methods=["POST"])
@admin_required
def editar_doctor(doc_id):
    nombre = request.form.get("nombre", "").strip()
    especialidad = request.form.get("especialidad", "").strip()
    cedula = request.form.get("cedula", "").strip() or "En trámite"
    foto_url = request.form.get("foto_url", "").strip()
    correo = request.form.get("correo", "").strip()
    password = request.form.get("password", "").strip()

    if nombre and correo and password:
        conn = get_db()
        try:
            conn.execute("""
                UPDATE doctores
                SET nombre = ?, especialidad = ?, cedula = ?, foto_url = ?, correo = ?, password = ?
                WHERE id = ?
            """, (nombre, especialidad, cedula, foto_url, correo, password, doc_id))
            conn.commit()
        except sqlite3.IntegrityError:
            pass
        finally:
            conn.close()

    return redirect(url_for("dashboard_admin"))


@app.route("/admin/doctores/eliminar/<int:doc_id>", methods=["POST"])
@admin_required
def eliminar_doctor(doc_id):
    conn = get_db()
    conn.execute("DELETE FROM doctores WHERE id = ?", (doc_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("dashboard_admin"))


@app.route("/logout-admin")
def logout_admin():
    session.clear()
    return redirect(url_for("login_admin"))


# --- APIs DE CITAS Y CONSULTA ---
@app.route("/api/horarios-ocupados", methods=["GET"])
def horarios_ocupados():
    doctor = request.args.get("doctor", "").strip()
    fecha = request.args.get("fecha", "").strip()

    if not doctor or not fecha:
        return jsonify({"ocupados": []})

    conn = get_db()
    filas = conn.execute("""
        SELECT hora FROM citas
        WHERE doctor = ? AND fecha = ? AND estatus IN ('pendiente_pago', 'confirmada')
    """, (doctor, fecha)).fetchall()
    conn.close()

    horas = [fila["hora"] for fila in filas]
    return jsonify({"ocupados": horas})


@app.route("/api/consultar-cita", methods=["GET"])
def consultar_cita():
    busqueda = request.args.get("q", "").strip().upper()
    if not busqueda:
        return jsonify({"status": "error", "message": "Ingresa tu folio (ej. SC-1234) o teléfono."}), 400

    solo_digitos = "".join(filter(str.isdigit, busqueda))

    conn = get_db()
    if busqueda.startswith("SC-") or len(solo_digitos) <= 5:
        folio_buscar = busqueda if busqueda.startswith("SC-") else f"SC-{solo_digitos}"
        citas = conn.execute(
            "SELECT folio, paciente_nombre, servicio, doctor, fecha, hora, estatus FROM citas WHERE folio = ?",
            (folio_buscar,)
        ).fetchall()
    else:
        citas = conn.execute(
            "SELECT folio, paciente_nombre, servicio, doctor, fecha, hora, estatus FROM citas WHERE REPLACE(REPLACE(paciente_telefono, ' ', ''), '-', '') LIKE ? ORDER BY fecha DESC, hora DESC",
            (f"%{solo_digitos}%",)
        ).fetchall()
    conn.close()

    if not citas:
        return jsonify({"status": "not_found", "message": "No encontramos ninguna cita con ese folio o teléfono."}), 404

    return jsonify({"status": "ok", "citas": [dict(c) for c in citas]})


@app.route("/api/citas", methods=["POST"])
def crear_cita():
    data = request.json
    doctor = data["doctor"].strip()
    fecha = data["fecha"].strip()
    hora = data["hora"].strip()

    conn = get_db()
    ya_ocupada = conn.execute("""
        SELECT id FROM citas
        WHERE doctor = ? AND fecha = ? AND hora = ? AND estatus IN ('pendiente_pago', 'confirmada')
    """, (doctor, fecha, hora)).fetchone()

    if ya_ocupada:
        conn.close()
        return jsonify({
            "status": "error",
            "message": "Ese horario ya fue reservado por otro paciente. Por favor elige otra hora."
        }), 409

    folio = f"SC-{random.randint(1000, 9999)}"

    conn.execute("""
        INSERT INTO citas (folio, paciente_nombre, paciente_telefono, referencia_pago, servicio, doctor, fecha, hora, estatus)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pendiente_pago')
    """, (
        folio,
        data["nombre"],
        data["telefono"],
        data.get("referencia", ""),
        data["servicio"],
        doctor,
        fecha,
        hora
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


@app.route("/api/citas/eliminar", methods=["POST"])
@admin_required
def eliminar_cita():
    data = request.json
    conn = get_db()
    conn.execute("DELETE FROM citas WHERE folio = ?", (data["folio"],))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(debug=True, port=5000)