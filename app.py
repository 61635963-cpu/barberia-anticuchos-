from flask import Flask, render_template, request, redirect, url_for, flash, session
from functools import wraps
import os
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv
from datetime import date

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "CAMBIA_ESTA_CLAVE_SECRETA_POR_UNA_NUEVA")

ADMIN_USER = os.getenv("ADMIN_USER", "edgar")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "MARCELOpk22")
DATABASE_URL = os.getenv("DATABASE_URL")

WHATSAPP_BARBERIA = "51902579525"
DIRECCION_BARBERIA = "Real y Ayacucho 203"

SERVICIOS_DETALLE = [
    {"codigo": "01", "nombre": "Corte de Cabello", "descripcion": "Corte a máquina o tijera + acabado", "duracion": "30 MIN", "precio": 25},
    {"codigo": "02", "nombre": "Corte + Barba", "descripcion": "Corte completo + perfilado de barba", "duracion": "45 MIN", "precio": 35},
    {"codigo": "03", "nombre": "Arreglo de Barba", "descripcion": "Perfilado y definición con toalla caliente", "duracion": "20 MIN", "precio": 18},
    {"codigo": "04", "nombre": "Corte + Cejas", "descripcion": "Corte de cabello + diseño de cejas", "duracion": "40 MIN", "precio": 30},
    {"codigo": "05", "nombre": "Corte Premium", "descripcion": "Asesoría de estilo + corte + barba + lavado", "duracion": "60 MIN", "precio": 45}
]

SERVICIOS = {s["nombre"]: s["precio"] for s in SERVICIOS_DETALLE}

BARBEROS_DETALLE = [
    {"nombre": "Carlos", "especialidad": "Master Barber • Degradados & Fade", "experiencia": "6 años de experiencia", "bio": "Especialista en cortes urbanos, mid fade y transiciones limpias a navaja.", "foto": "https://images.unsplash.com/photo-1534308143481-c55f00be8bd7?auto=format&fit=crop&w=600&q=80"},
    {"nombre": "Miguel", "especialidad": "Especialista en Barba & Clásicos", "experiencia": "5 años de experiencia", "bio": "Experto en perfilado de barba con toalla caliente, tijera clásica y asesoría facial.", "foto": "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?auto=format&fit=crop&w=600&q=80"},
    {"nombre": "Andrés", "especialidad": "Estilista Urbano & Colorimetría", "experiencia": "4 años de experiencia", "bio": "Enfocado en texturizados modernos, diseño de cejas y cambios de look completos.", "foto": "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?auto=format&fit=crop&w=600&q=80"},
    {"nombre": "Luis", "especialidad": "Freestyle & Diseño a Navaja", "experiencia": "4 años de experiencia", "bio": "Especialista en líneas, grecas personalizadas y cortes taper con acabado impecable.", "foto": "https://images.unsplash.com/photo-1593702288056-7927b442d0fa?auto=format&fit=crop&w=600&q=80"},
    {"nombre": "Mateo", "especialidad": "Corte Ejecutivo & Tijera", "experiencia": "3 años de experiencia", "bio": "Atención detallada en cortes ejecutivos, peinados clásicos y cuidado capilar.", "foto": "https://images.unsplash.com/photo-1605497788044-5a32c7078486?auto=format&fit=crop&w=600&q=80"}
]

BARBEROS = [b["nombre"] for b in BARBEROS_DETALLE]
HORARIOS = ["09:00", "10:00", "11:00", "12:00", "14:00", "15:00", "16:00", "17:00", "18:00"]
def requiere_admin(funcion):
    @wraps(funcion)
    def decorada(*args, **kwargs):
        if not session.get("admin"):
            flash("Debes iniciar sesión como administrador.")
            return redirect(url_for("login"))
        return funcion(*args, **kwargs)
    return decorada


def conectar():
    if not DATABASE_URL:
        raise RuntimeError("Falta configurar DATABASE_URL en las variables de entorno.")
    return psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)


def inicializar_db():
    with conectar() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS reservas (
                    id SERIAL PRIMARY KEY,
                    nombre TEXT NOT NULL,
                    telefono TEXT NOT NULL,
                    servicio TEXT NOT NULL,
                    precio REAL NOT NULL,
                    barbero TEXT NOT NULL,
                    fecha TEXT NOT NULL,
                    hora TEXT NOT NULL,
                    estado TEXT DEFAULT 'Pendiente',
                    UNIQUE(barbero, fecha, hora)
                )
            """)
        conn.commit()


def obtener_ocupados():
    hoy = date.today().isoformat()
    with conectar() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT barbero, fecha, hora FROM reservas WHERE fecha >= %s AND estado != 'Cancelada'", (hoy,))
            return [dict(fila) for fila in cur.fetchall()]


@app.route("/")
def inicio():
    ultima_reserva = session.pop("ultima_reserva", None)
    return render_template("index.html", servicios=SERVICIOS, servicios_detalle=SERVICIOS_DETALLE, barberos=BARBEROS, barberos_detalle=BARBEROS_DETALLE, horarios=HORARIOS, fecha_min=date.today().isoformat(), ocupados=obtener_ocupados(), ultima_reserva=ultima_reserva, whatsapp_barberia=WHATSAPP_BARBERIA, direccion_barberia=DIRECCION_BARBERIA)


@app.route("/reservar", methods=["POST"])
def reservar():
    nombre = request.form.get("nombre", "").strip()
    telefono = request.form.get("telefono", "").strip()
    servicio = request.form.get("servicio", "")
    barbero = request.form.get("barbero", "")
    fecha = request.form.get("fecha", "")
    hora = request.form.get("hora", "")

    if not all([nombre, telefono, servicio, barbero, fecha, hora]) or servicio not in SERVICIOS or barbero not in BARBEROS or hora not in HORARIOS:
        flash("Verifica los datos de tu reserva.")
        return redirect(url_for("inicio"))

    try:
        if date.fromisoformat(fecha) < date.today():
            flash("No puedes reservar una fecha pasada.")
            return redirect(url_for("inicio"))
    except ValueError:
        flash("Fecha inválida.")
        return redirect(url_for("inicio"))

    try:
        with conectar() as conn:
            with conn.cursor() as cur:
                cur.execute("INSERT INTO reservas (nombre, telefono, servicio, precio, barbero, fecha, hora) VALUES (%s, %s, %s, %s, %s, %s, %s)", (nombre, telefono, servicio, SERVICIOS[servicio], barbero, fecha, hora))
            conn.commit()
        session["ultima_reserva"] = {"nombre": nombre, "servicio": servicio, "barbero": barbero, "fecha": fecha, "hora": hora}
        flash("¡Tu reserva fue registrada correctamente!")
    except psycopg2.IntegrityError:
        flash("Ese barbero ya tiene una reserva en ese horario.")
    return redirect(url_for("inicio"))@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("admin"):
        return redirect(url_for("administrador"))
    if request.method == "POST":
        if request.form.get("username", "").strip() == ADMIN_USER and request.form.get("password", "") == ADMIN_PASSWORD:
            session.clear()
            session["admin"] = True
            flash("Bienvenido, administrador.")
            return redirect(url_for("administrador"))
        flash("Usuario o contraseña incorrectos.")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@requiere_admin
def logout():
    session.clear()
    flash("Sesión cerrada correctamente.")
    return redirect(url_for("inicio"))


@app.route("/admin")
@requiere_admin
def administrador():
    with conectar() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM reservas ORDER BY fecha DESC, hora DESC")
            reservas = cur.fetchall()
    ingresos_completados = sum(r["precio"] for r in reservas if r["estado"] == "Completada")
    pendientes = sum(1 for r in reservas if r["estado"] == "Pendiente")
    return render_template("index.html", servicios=SERVICIOS, servicios_detalle=SERVICIOS_DETALLE, barberos=BARBEROS, barberos_detalle=BARBEROS_DETALLE, horarios=HORARIOS, fecha_min=date.today().isoformat(), ocupados=obtener_ocupados(), reservas=reservas, ingresos_completados=ingresos_completados, pendientes=pendientes, whatsapp_barberia=WHATSAPP_BARBERIA, direccion_barberia=DIRECCION_BARBERIA, admin=True)


@app.route("/admin/estado/<int:id>", methods=["POST"])
@requiere_admin
def cambiar_estado(id):
    estado = request.form.get("estado")
    if estado not in ["Pendiente", "Confirmada", "Completada", "Cancelada"]:
        flash("Estado inválido.")
        return redirect(url_for("administrador"))
    with conectar() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE reservas SET estado = %s WHERE id = %s", (estado, id))
        conn.commit()
    flash("Estado actualizado.")
    return redirect(url_for("administrador"))


@app.route("/admin/eliminar/<int:id>", methods=["POST"])
@requiere_admin
def eliminar(id):
    with conectar() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM reservas WHERE id = %s", (id,))
        conn.commit()
    flash("Reserva eliminada.")
    return redirect(url_for("administrador"))


try:
    inicializar_db()
except Exception as e:
    print("Error inicializando DB:", e)

if __name__ == "__main__":
    app.run(debug=True)