import os
import sqlite3
from datetime import date
from flask import Flask, render_template, request, redirect, url_for, session, flash
import psycopg2
from psycopg2.extras import RealDictCursor

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "barberia_anticuchos_2026_secreto")

ADMIN_USER = os.getenv("ADMIN_USER", "edgar").strip()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "MARCELOQT2009QUISPE").strip()
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

DIRECCION_BARBERIA = os.getenv("DIRECCION_BARBERIA", "Real y Ayacucho 203, Huancayo").strip()
WHATSAPP_BARBERIA = os.getenv("WHATSAPP_BARBERIA", "51902579525").strip()

BARBEROS_DETALLE = [
    {
        "nombre": "Carlos",
        "experiencia": "+4 Años de Exp.",
        "especialidad": "Low Fade & Textura",
        "bio": "Dominio de degradados suaves, cortes urbanos y diseño de contornos con precisión.",
        "foto": "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=600",
    },
    {
        "nombre": "Luis",
        "experiencia": "+5 Años de Exp.",
        "especialidad": "Barba & Ritual a Navaja",
        "bio": "Especialista en perfilado de barba, afeitado tradicional y cuidado facial post-corte.",
        "foto": "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=600",
    },
    {
        "nombre": "Diego",
        "experiencia": "+3 Años de Exp.",
        "especialidad": "Estilos Modernos & Crop",
        "bio": "Cortes actuales, acabados limpios y asesoría personalizada según el tipo de rostro.",
        "foto": "https://images.unsplash.com/photo-1506794778202-cad84cf45f1d?w=600",
    },
    {
        "nombre": "Mateo",
        "experiencia": "+6 Años de Exp.",
        "especialidad": "Skin Fade & Perfilado",
        "bio": "Degradados al cero, líneas marcadas y acabado prolijo con productos profesionales.",
        "foto": "https://images.unsplash.com/photo-1519085360753-af0119f7cbe7?w=600",
    },
]

SERVICIOS_DETALLE = [
    {
        "codigo": "01",
        "nombre": "Corte Clásico o Fade",
        "descripcion": "Asesoría de estilo, lavado y acabado a navaja.",
        "duracion": "35 min",
        "precio": 25,
    },
    {
        "codigo": "02",
        "nombre": "Corte + Perfilado de Barba",
        "descripcion": "Corte completo más diseño y perfilado de barba con hidratación.",
        "duracion": "50 min",
        "precio": 35,
    },
    {
        "codigo": "03",
        "nombre": "Solo Barba",
        "descripcion": "Perfilado, rebaje y acabado a navaja.",
        "duracion": "20 min",
        "precio": 15,
    },
    {
        "codigo": "04",
        "nombre": "Corte + Diseño de Cejas",
        "descripcion": "Corte de cabello a elección más perfilado limpio de cejas.",
        "duracion": "40 min",
        "precio": 30,
    },
    {
        "codigo": "05",
        "nombre": "Ritual Completo (Corte, Barba y Toalla Caliente)",
        "descripcion": "Experiencia integral con vapor/toalla caliente, perfilado y masaje relajante.",
        "duracion": "65 min",
        "precio": 45,
    },
    {
        "codigo": "06",
        "nombre": "Limpieza Facial Express",
        "descripcion": "Exfoliación suave, mascarilla revitalizante e hidratación facial.",
        "duracion": "25 min",
        "precio": 20,
    },
]

HORARIOS_DISPONIBLES = [
    "09:00", "10:00", "11:00", "12:00",
    "14:00", "15:00", "16:00", "17:00", "18:00"
]

_DB_INITIALIZED = False
_MEMORIA_RESERVAS = []
_MEMORIA_NEXT_ID = 1


def obtener_precio_servicio(nombre_servicio):
    for s in SERVICIOS_DETALLE:
        if s["nombre"] == nombre_servicio:
            return float(s["precio"])
    return 0.0


def get_db_connection():
    db_url = os.getenv("DATABASE_URL", "").strip() or DATABASE_URL
    if db_url:
        url = db_url
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        conn = psycopg2.connect(url, sslmode="require", connect_timeout=8)
        return conn, True
    conn = sqlite3.connect("/tmp/barberia.db", timeout=8)
    conn.row_factory = sqlite3.Row
    return conn, False


def ensure_db_initialized():
    global _DB_INITIALIZED
    if _DB_INITIALIZED:
        return
    try:
        conn, is_pg = get_db_connection()
        cur = conn.cursor()
        if is_pg:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS reservas (
                    id SERIAL PRIMARY KEY,
                    nombre TEXT NOT NULL,
                    telefono TEXT NOT NULL,
                    servicio TEXT NOT NULL,
                    precio DOUBLE PRECISION DEFAULT 0,
                    barbero TEXT DEFAULT 'Cualquiera',
                    fecha TEXT NOT NULL,
                    hora TEXT NOT NULL,
                    estado TEXT DEFAULT 'Pendiente',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
        else:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS reservas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nombre TEXT NOT NULL,
                    telefono TEXT NOT NULL,
                    servicio TEXT NOT NULL,
                    precio REAL DEFAULT 0,
                    barbero TEXT DEFAULT 'Cualquiera',
                    fecha TEXT NOT NULL,
                    hora TEXT NOT NULL,
                    estado TEXT DEFAULT 'Pendiente',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
        conn.commit()
        cur.close()
        conn.close()
        _DB_INITIALIZED = True
    except Exception as e:
        print("Error inicializando BD:", repr(e))


def normalizar_reserva(raw):
    item = dict(raw)
    item["nombre"] = str(item.get("nombre") or "")
    item["telefono"] = str(item.get("telefono") or "")
    item["servicio"] = str(item.get("servicio") or "")
    item["precio"] = float(
        item.get("precio")
        if item.get("precio") is not None
        else obtener_precio_servicio(item["servicio"])
    )
    item["barbero"] = str(item.get("barbero") or "Cualquiera")
    item["fecha"] = str(item.get("fecha") or "")[:10]
    item["hora"] = str(item.get("hora") or "")[:5]
    item["estado"] = str(item.get("estado") or "Pendiente")
    return item


def obtener_reservas_y_ocupados():
    ensure_db_initialized()
    reservas = []
    ocupados = []
    db_ok = False

    try:
        conn, is_pg = get_db_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor) if is_pg else conn.cursor()
        cur.execute("SELECT * FROM reservas ORDER BY id DESC")
        rows = cur.fetchall()
        cur.close()
        conn.close()
        db_ok = True

        for r in rows:
            item = normalizar_reserva(r)
            reservas.append(item)
            if item["estado"] != "Cancelada":
                ocupados.append({
                    "barbero": item["barbero"],
                    "fecha": item["fecha"],
                    "hora": item["hora"],
                })
    except Exception as e:
        print("Error consultando reservas:", repr(e))

    if not db_ok:
        for r in reversed(_MEMORIA_RESERVAS):
            item = normalizar_reserva(r)
            reservas.append(item)
            if item["estado"] != "Cancelada":
                ocupados.append({
                    "barbero": item["barbero"],
                    "fecha": item["fecha"],
                    "hora": item["hora"],
                })

    return reservas, ocupados


def hay_cruce_horario(barbero, fecha, hora):
    _, ocupados = obtener_reservas_y_ocupados()
    barberos_fijos = [b["nombre"] for b in BARBEROS_DETALLE]

    en_misma_fecha_hora = [
        c for c in ocupados
        if str(c.get("fecha") or "")[:10] == fecha[:10] and str(c.get("hora") or "")[:5] == hora[:5]
    ]

    if not en_misma_fecha_hora:
        return False

    if barbero == "Cualquiera":
        hay_cualquiera = any(c.get("barbero") == "Cualquiera" for c in en_misma_fecha_hora)
        ocupados_fijos = {
            c.get("barbero") for c in en_misma_fecha_hora
            if c.get("barbero") in barberos_fijos
        }
        return hay_cualquiera or (len(barberos_fijos) > 0 and len(ocupados_fijos) >= len(barberos_fijos))

    return any(
        c.get("barbero") in (barbero, "Cualquiera")
        for c in en_misma_fecha_hora
    )


@app.route("/", methods=["GET"])
def index():
    reservas, ocupados = obtener_reservas_y_ocupados()
    es_admin = bool(session.get("admin"))
    pendientes = sum(1 for r in reservas if r.get("estado") == "Pendiente")
    ingresos_completados = sum(
        float(
            r.get("precio")
            if r.get("precio") is not None
            else obtener_precio_servicio(r.get("servicio"))
        )
        for r in reservas
        if r.get("estado") == "Completada"
    )
    barberos_nombres = [b["nombre"] for b in BARBEROS_DETALLE] + ["Cualquiera"]
    ultima_reserva = session.pop("ultima_reserva", None)

    return render_template(
        "index.html",
        direccion_barberia=DIRECCION_BARBERIA,
        whatsapp_barberia=WHATSAPP_BARBERIA,
        barberos_detalle=BARBEROS_DETALLE,
        servicios_detalle=SERVICIOS_DETALLE,
        barberos=barberos_nombres,
        fecha_min=date.today().isoformat(),
        horarios=HORARIOS_DISPONIBLES,
        ocupados=ocupados,
        admin=es_admin,
        reservas=reservas if es_admin else [],
        pendientes=pendientes,
        ingresos_completados=ingresos_completados,
        ultima_reserva=ultima_reserva,
    )


@app.route("/reservar", methods=["POST"])
def reservar():
    global _MEMORIA_NEXT_ID
    ensure_db_initialized()
    nombre = request.form.get("nombre", "").strip()
    telefono = request.form.get("telefono", "").strip()
    servicio = request.form.get("servicio", "").strip()
    barbero = request.form.get("barbero", "Cualquiera").strip() or "Cualquiera"
    fecha = request.form.get("fecha", "").strip()[:10]
    hora = request.form.get("hora", "").strip()[:5]

    if not all([nombre, telefono, servicio, fecha, hora]):
        flash("Por favor completa todos los campos obligatorios.")
        return redirect(url_for("index"))

    if hay_cruce_horario(barbero, fecha, hora):
        flash(f"Ese horario ({hora}) ya está ocupado para {barbero} el {fecha}. Elige otra hora o barbero.")
        return redirect(url_for("index"))

    precio = obtener_precio_servicio(servicio)
    conn = None

    try:
        conn, is_pg = get_db_connection()
        cur = conn.cursor()
        if is_pg:
            cur.execute(
                """
                INSERT INTO reservas (nombre, telefono, servicio, precio, barbero, fecha, hora)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (nombre, telefono, servicio, precio, barbero, fecha, hora),
            )
        else:
            cur.execute(
                """
                INSERT INTO reservas (nombre, telefono, servicio, precio, barbero, fecha, hora)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (nombre, telefono, servicio, precio, barbero, fecha, hora),
            )
        conn.commit()
        cur.close()
        conn.close()

        session["ultima_reserva"] = {
            "nombre": nombre,
            "telefono": telefono,
            "servicio": servicio,
            "precio": f"{precio:.2f}",
            "barbero": barbero,
            "fecha": fecha,
            "hora": hora,
        }
        flash("¡Reserva registrada con éxito! Te esperamos en Barbería Anticuchos.")
    except Exception as e:
        if conn is not None:
            try:
                conn.rollback()
                conn.close()
            except Exception:
                pass
        print("Error guardando reserva:", repr(e))

        _MEMORIA_RESERVAS.append({
            "id": _MEMORIA_NEXT_ID,
            "nombre": nombre,
            "telefono": telefono,
            "servicio": servicio,
            "precio": precio,
            "barbero": barbero,
            "fecha": fecha,
            "hora": hora,
            "estado": "Pendiente",
        })
        _MEMORIA_NEXT_ID += 1

        session["ultima_reserva"] = {
            "nombre": nombre,
            "telefono": telefono,
            "servicio": servicio,
            "precio": f"{precio:.2f}",
            "barbero": barbero,
            "fecha": fecha,
            "hora": hora,
        }
        flash(
            f"¡Reserva registrada! (Nota: fallo de conexión BD: {str(e)[:120]})"
        )

    return redirect(url_for("index"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        usuario = request.form.get("username", "").strip()
        clave = request.form.get("password", "").strip()

        if usuario.lower() == ADMIN_USER.lower() and clave == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect(url_for("index"))
        flash("Usuario o contraseña incorrectos.")

    return render_template("login.html")


@app.route("/admin", methods=["GET"])
def admin():
    if not session.get("admin"):
        return redirect(url_for("login"))
    return redirect(url_for("index"))


@app.route("/admin/estado/<int:reserva_id>", methods=["POST", "GET"])
def cambiar_estado_form(reserva_id):
    if not session.get("admin"):
        return redirect(url_for("login"))

    ensure_db_initialized()
    nuevo_estado = request.form.get("estado", "Pendiente").strip()
    conn = None
    actualizado_bd = False
    try:
        conn, is_pg = get_db_connection()
        cur = conn.cursor()
        if is_pg:
            cur.execute("UPDATE reservas SET estado = %s WHERE id = %s", (nuevo_estado, reserva_id))
        else:
            cur.execute("UPDATE reservas SET estado = ? WHERE id = ?", (nuevo_estado, reserva_id))
        conn.commit()
        cur.close()
        conn.close()
        actualizado_bd = True
        flash("Estado de la reserva actualizado.")
    except Exception as e:
        if conn is not None:
            try:
                conn.rollback()
                conn.close()
            except Exception:
                pass
        print("Error actualizando estado:", repr(e))

    if not actualizado_bd:
        for r in _MEMORIA_RESERVAS:
            if r.get("id") == reserva_id:
                r["estado"] = nuevo_estado
                flash("Estado actualizado.")
                break

    return redirect(url_for("index"))


@app.route("/admin/estado/<int:reserva_id>/<nuevo_estado>", methods=["POST", "GET"])
def cambiar_estado(reserva_id, nuevo_estado):
    if not session.get("admin"):
        return redirect(url_for("login"))

    ensure_db_initialized()
    conn = None
    actualizado_bd = False
    try:
        conn, is_pg = get_db_connection()
        cur = conn.cursor()
        if is_pg:
            cur.execute("UPDATE reservas SET estado = %s WHERE id = %s", (nuevo_estado, reserva_id))
        else:
            cur.execute("UPDATE reservas SET estado = ? WHERE id = ?", (nuevo_estado, reserva_id))
        conn.commit()
        cur.close()
        conn.close()
        actualizado_bd = True
        flash("Estado de la reserva actualizado.")
    except Exception as e:
        if conn is not None:
            try:
                conn.rollback()
                conn.close()
            except Exception:
                pass
        print("Error actualizando estado:", repr(e))

    if not actualizado_bd:
        for r in _MEMORIA_RESERVAS:
            if r.get("id") == reserva_id:
                r["estado"] = nuevo_estado
                flash("Estado actualizado.")
                break

    return redirect(url_for("index"))


@app.route("/admin/eliminar/<int:reserva_id>", methods=["POST", "GET"])
def eliminar_reserva(reserva_id):
    if not session.get("admin"):
        return redirect(url_for("login"))

    ensure_db_initialized()
    conn = None
    eliminado_bd = False
    try:
        conn, is_pg = get_db_connection()
        cur = conn.cursor()
        if is_pg:
            cur.execute("DELETE FROM reservas WHERE id = %s", (reserva_id,))
        else:
            cur.execute("DELETE FROM reservas WHERE id = ?", (reserva_id,))
        conn.commit()
        cur.close()
        conn.close()
        eliminado_bd = True
        flash("Reserva eliminada.")
    except Exception as e:
        if conn is not None:
            try:
                conn.rollback()
                conn.close()
            except Exception:
                pass
        print("Error eliminando reserva:", repr(e))

    if not eliminado_bd:
        global _MEMORIA_RESERVAS
        _MEMORIA_RESERVAS = [r for r in _MEMORIA_RESERVAS if r.get("id") != reserva_id]
        flash("Reserva eliminada.")

    return redirect(url_for("index"))


@app.route("/logout", methods=["GET", "POST"])
def logout():
    session.pop("admin", None)
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)
