import os
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, session, flash
import psycopg2
from psycopg2.extras import RealDictCursor

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "barberia_anticuchos_2026_secreto")

ADMIN_USER = os.getenv("ADMIN_USER", "edgar")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "MARCELOpk22")
DATABASE_URL = os.getenv("DATABASE_URL")


def get_db_connection():
    if DATABASE_URL:
        url = DATABASE_URL
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        conn = psycopg2.connect(url, sslmode="require")
        return conn, True
    conn = sqlite3.connect("barberia.db")
    conn.row_factory = sqlite3.Row
    return conn, False


def init_db():
    conn, is_pg = get_db_connection()
    cur = conn.cursor()
    if is_pg:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS reservas (
                id SERIAL PRIMARY KEY,
                nombre TEXT NOT NULL,
                telefono TEXT NOT NULL,
                servicio TEXT NOT NULL,
                barbero TEXT DEFAULT 'Cualquiera',
                fecha TEXT NOT NULL,
                hora TEXT NOT NULL,
                estado TEXT DEFAULT 'Pendiente',
                creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
    else:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS reservas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                telefono TEXT NOT NULL,
                servicio TEXT NOT NULL,
                barbero TEXT DEFAULT 'Cualquiera',
                fecha TEXT NOT NULL,
                hora TEXT NOT NULL,
                estado TEXT DEFAULT 'Pendiente',
                creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
    conn.commit()
    cur.close()
    conn.close()


try:
    init_db()
except Exception as e:
    print("Error inicializando BD:", e)


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@app.route("/reservar", methods=["POST"])
def reservar():
    nombre = request.form.get("nombre", "").strip()
    telefono = request.form.get("telefono", "").strip()
    servicio = request.form.get("servicio", "").strip()
    barbero = request.form.get("barbero", "Cualquiera").strip()
    fecha = request.form.get("fecha", "").strip()
    hora = request.form.get("hora", "").strip()

    if not all([nombre, telefono, servicio, fecha, hora]):
        flash("Por favor completa todos los campos obligatorios.")
        return redirect(url_for("index"))

    conn, is_pg = get_db_connection()
    cur = conn.cursor()
    if is_pg:
        cur.execute(
            """
            INSERT INTO reservas (nombre, telefono, servicio, barbero, fecha, hora)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (nombre, telefono, servicio, barbero, fecha, hora),
        )
    else:
        cur.execute(
            """
            INSERT INTO reservas (nombre, telefono, servicio, barbero, fecha, hora)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (nombre, telefono, servicio, barbero, fecha, hora),
        )
    conn.commit()
    cur.close()
    conn.close()

    flash("¡Reserva registrada con éxito! Te esperamos en Barbería Anticuchos.")
    return redirect(url_for("index"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        usuario = request.form.get("username", "").strip()
        clave = request.form.get("password", "").strip()

        if usuario.lower() == ADMIN_USER.lower() and clave == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect(url_for("admin"))
        flash("Usuario o contraseña incorrectos.")

    return render_template("login.html")


@app.route("/admin", methods=["GET"])
def admin():
    if not session.get("admin"):
        return redirect(url_for("login"))

    conn, is_pg = get_db_connection()
    if is_pg:
        cur = conn.cursor(cursor_factory=RealDictCursor)
    else:
        cur = conn.cursor()

    cur.execute("SELECT * FROM reservas ORDER BY fecha DESC, hora ASC")
    reservas = cur.fetchall()
    cur.close()
    conn.close()

    return render_template("admin.html", reservas=reservas)


@app.route("/admin/estado/<int:reserva_id>/<nuevo_estado>", methods=["POST", "GET"])
def cambiar_estado(reserva_id, nuevo_estado):
    if not session.get("admin"):
        return redirect(url_for("login"))

    conn, is_pg = get_db_connection()
    cur = conn.cursor()
    if is_pg:
        cur.execute("UPDATE reservas SET estado = %s WHERE id = %s", (nuevo_estado, reserva_id))
    else:
        cur.execute("UPDATE reservas SET estado = ? WHERE id = ?", (nuevo_estado, reserva_id))
    conn.commit()
    cur.close()
    conn.close()

    return redirect(url_for("admin"))


@app.route("/admin/eliminar/<int:reserva_id>", methods=["POST", "GET"])
def eliminar_reserva(reserva_id):
    if not session.get("admin"):
        return redirect(url_for("login"))

    conn, is_pg = get_db_connection()
    cur = conn.cursor()
    if is_pg:
        cur.execute("DELETE FROM reservas WHERE id = %s", (reserva_id,))
    else:
        cur.execute("DELETE FROM reservas WHERE id = ?", (reserva_id,))
    conn.commit()
    cur.close()
    conn.close()

    return redirect(url_for("admin"))


@app.route("/logout")
def logout():
    session.pop("admin", None)
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True)
