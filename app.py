
import os
import unicodedata
import psycopg2

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    send_file,
    session
)

from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv
from werkzeug.security import check_password_hash

from datetime import date, datetime
from io import BytesIO
from decimal import Decimal, InvalidOperation
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    SimpleDocTemplate,
    Image,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)

# Cargar las variables del archivo .env
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv(
    "SECRET_KEY",
    "taller-mecanico-clave-sesion-2026"
)

from reportes import bp_reportes
app.register_blueprint(bp_reportes)

ROL_ETIQUETAS = {
    "ADMIN": "Administrador",
    "OPERADOR": "Operador",
    "MECANICO": "Mecánico",
    "REPORTES": "Reportes",
}

ENDPOINTS_PUBLICOS = {"login", "logout", "static"}

ENDPOINTS_OPERADOR = {
    "inicio",
    "clientes",
    "editar_cliente",
    "cambiar_estado_cliente",
    "vehiculos",
    "editar_vehiculo",
    "cambiar_estado_vehiculo",
    "historial_vehiculo",
    "gestionar_citas",
    "cancelar_cita",
    "marcar_no_asistio",
    "reprogramar_cita",
    "gestionar_ordenes",
    "orden_sin_cita",
    "detalle_orden",
    "actualizar_detalle_orden",
    "finalizar_orden",
    "generar_detalle_pdf",
    "pagos_orden",
    "entregar_vehiculo",
    "emitir_documento",
    "lista_documentos",
    "pdf_documento_emitido",
}

ENDPOINTS_MECANICO = {
    "gestionar_ordenes",
    "detalle_orden",
    "actualizar_detalle_orden",
    "finalizar_orden",
    "generar_detalle_pdf",
}

ENDPOINTS_REPORTES = {
    "reportes.ver_reportes",
}


def normalizar_username(valor):
    texto = unicodedata.normalize("NFKD", (valor or "").strip().lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def pagina_inicio_rol(rol):
    if rol == "MECANICO":
        return url_for("gestionar_ordenes")
    if rol == "REPORTES":
        return url_for("reportes.ver_reportes")
    return url_for("inicio")


@app.context_processor
def inyectar_usuario_actual():
    usuario = session.get("usuario")
    rol = usuario.get("rol") if usuario else None
    return {
        "usuario_actual": usuario,
        "rol_etiqueta": ROL_ETIQUETAS.get(rol, rol) if rol else None,
        "inicio_rol_url": pagina_inicio_rol(rol) if rol else url_for("login"),
    }


@app.before_request
def controlar_acceso_y_roles():
    endpoint = request.endpoint

    if endpoint is None or endpoint in ENDPOINTS_PUBLICOS:
        return None

    usuario = session.get("usuario")
    if not usuario:
        return redirect(url_for("login", next=request.path))

    rol = usuario.get("rol")

    if rol == "ADMIN":
        return None

    if rol == "OPERADOR":
        if endpoint in ENDPOINTS_OPERADOR:
            return None
        return redirect(url_for("inicio", resultado="sin_permiso"))

    if rol == "MECANICO":
        if endpoint == "inicio":
            return redirect(url_for("gestionar_ordenes"))
        if endpoint == "gestionar_ordenes" and request.method != "GET":
            return redirect(url_for(
                "gestionar_ordenes",
                resultado="sin_permiso"
            ))
        if endpoint in ENDPOINTS_MECANICO:
            return None
        return redirect(url_for(
            "gestionar_ordenes",
            resultado="sin_permiso"
        ))

    if rol == "REPORTES":
        if endpoint == "inicio":
            return redirect(url_for("reportes.ver_reportes"))
        if endpoint in ENDPOINTS_REPORTES and request.method == "GET":
            return None
        return redirect(url_for("reportes.ver_reportes"))

    session.clear()
    return redirect(url_for("login"))


def encabezado_taller_pdf(estilos):
    logo = Image(
        os.path.join(app.static_folder, "images", "logo-taller-mecanico.png"),
        width=52,
        height=52,
        mask="auto"
    )
    titulo = Paragraph("TALLER MECÁNICO", estilos["Title"])
    encabezado = Table([[logo, titulo]], colWidths=[64, 468])
    encabezado.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0)
    ]))
    return encabezado


# Conexión con PostgreSQL
def obtener_conexion():
    return psycopg2.connect(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )


# Inicio de sesión
@app.route("/login", methods=["GET", "POST"])
def login():

    if session.get("usuario"):
        return redirect(pagina_inicio_rol(session["usuario"].get("rol")))

    error = None
    username_ingresado = ""

    if request.method == "POST":
        username_ingresado = request.form.get("username", "").strip()
        username = normalizar_username(username_ingresado)
        password = request.form.get("password", "")

        if not username or not password:
            error = "Ingresá tu usuario y contraseña."
        else:
            conexion = None
            try:
                conexion = obtener_conexion()
                with conexion.cursor(
                    cursor_factory=RealDictCursor
                ) as cursor:
                    cursor.execute("""
                        SELECT
                            id_usuario,
                            username,
                            nombre_completo,
                            password_hash,
                            rol,
                            activo
                        FROM taller.usuarios
                        WHERE username = %s
                    """, (username,))
                    usuario = cursor.fetchone()

                if (usuario is None
                        or not usuario["activo"]
                        or not check_password_hash(
                            usuario["password_hash"], password
                        )):
                    error = "Usuario o contraseña incorrectos."
                else:
                    session.clear()
                    session["usuario"] = {
                        "id_usuario": usuario["id_usuario"],
                        "username": usuario["username"],
                        "nombre_completo": usuario["nombre_completo"],
                        "rol": usuario["rol"],
                    }
                    return redirect(pagina_inicio_rol(usuario["rol"]))

            except psycopg2.Error:
                app.logger.exception("Error al autenticar usuario")
                error = (
                    "No se pudo verificar el usuario. Verificá que la tabla "
                    "taller.usuarios esté creada en la base de datos."
                )
            finally:
                if conexion is not None:
                    conexion.close()

    return render_template(
        "login.html",
        error=error,
        username=username_ingresado
    )


# Cierre de sesión
@app.route("/logout", methods=["GET", "POST"])
def logout():
    session.clear()
    return redirect(url_for("login", cerrado="1"))


# Página principal
@app.route("/")
def inicio():

    conexion = obtener_conexion()

    try:
        with conexion.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            
            # Estadísticas generales
            cursor.execute("""
                SELECT
                    (SELECT COUNT(*)
                    FROM taller.clientes
                    WHERE activo = TRUE) AS clientes,

                    (SELECT COUNT(*)
                    FROM taller.vehiculos
                    WHERE activo = TRUE) AS vehiculos,

                    (SELECT COUNT(*)
                    FROM taller.citas
                    WHERE estado IN ('PROGRAMADA', 'CONFIRMADA')
                    AND fecha >= CURRENT_DATE) AS citas,

                    (SELECT COUNT(*)
                    FROM taller.citas
                    WHERE estado IN ('PROGRAMADA', 'CONFIRMADA')
                    AND fecha < CURRENT_DATE) AS citas_vencidas,

                    (SELECT COUNT(*)
                    FROM taller.citas
                    WHERE estado = 'NO_ASISTIO') AS citas_no_asistio,

                    (SELECT COUNT(*)
                    FROM taller.ordenes_trabajo
                    WHERE estado IN ('ABIERTA', 'EN_PROCESO'))
                    AS ordenes;
            """)


            estadisticas = cursor.fetchone()

            # Consultar próximas citas
            cursor.execute("""
                SELECT
                    cl.nombre AS cliente,
                    v.placa,
                    c.fecha,
                    c.turno,
                    c.estado
                FROM taller.citas c
                JOIN taller.vehiculos v
                    ON c.id_vehiculo = v.id_vehiculo
                JOIN taller.clientes cl
                    ON v.id_cliente = cl.id_cliente
                WHERE c.estado IN ('PROGRAMADA', 'CONFIRMADA')
                  AND c.fecha >= CURRENT_DATE
                ORDER BY c.fecha, c.turno
                LIMIT 10;
            """)

            citas = cursor.fetchall()

        return render_template(
            "index.html",
            datos=estadisticas,
            citas=citas
        )

    finally:
        conexion.close()



# Módulo para consultar y registrar clientes
@app.route("/clientes", methods=["GET", "POST"])
def clientes():

    error = None

    if request.method == "POST":

        nombre = request.form.get("nombre", "").strip()
        telefono = request.form.get("telefono", "").strip()
        correo = request.form.get("correo", "").strip() or None
        direccion = request.form.get("direccion", "").strip() or None

        if not nombre or not telefono:
            error = "El nombre y el teléfono son obligatorios."

        else:
            conexion = obtener_conexion()

            try:
                with conexion.cursor() as cursor:
                    cursor.execute("""
                        INSERT INTO taller.clientes
                        (nombre, telefono, correo, direccion)
                        VALUES (%s, %s, %s, %s)
                    """, (nombre, telefono, correo, direccion))

                conexion.commit()
                return redirect(url_for("clientes"))

            except psycopg2.Error:
                conexion.rollback()
                app.logger.exception("Error al registrar cliente")
                error = "No se pudo guardar el cliente."

            finally:
                conexion.close()

    conexion = obtener_conexion()

    try:
        with conexion.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT
                    id_cliente,
                    nombre,
                    telefono,
                    correo,
                    direccion,
                    activo
                FROM taller.clientes
                ORDER BY activo DESC, id_cliente DESC
            """)

            lista_clientes = cursor.fetchall()

    finally:
        conexion.close()

    return render_template(
        "clientes.html",
        clientes=lista_clientes,
        error=error
    )


# Editar información de un cliente
@app.route("/clientes/<int:id_cliente>/editar", methods=["GET", "POST"])
def editar_cliente(id_cliente):

    error = None
    conexion = obtener_conexion()

    try:
        with conexion.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT
                    id_cliente,
                    nombre,
                    telefono,
                    correo,
                    direccion,
                    activo
                FROM taller.clientes
                WHERE id_cliente = %s
            """, (id_cliente,))

            cliente = cursor.fetchone()

        if cliente is None:
            return "Cliente no encontrado", 404

        if request.method == "POST":

            nombre = request.form.get("nombre", "").strip()
            telefono = request.form.get("telefono", "").strip()
            correo = request.form.get("correo", "").strip() or None
            direccion = request.form.get("direccion", "").strip() or None

            if not nombre or not telefono:
                error = "El nombre y el teléfono son obligatorios."

            else:
                try:
                    with conexion.cursor() as cursor:

                        cursor.execute("""
                            UPDATE taller.clientes
                            SET nombre = %s,
                                telefono = %s,
                                correo = %s,
                                direccion = %s
                            WHERE id_cliente = %s
                            RETURNING id_cliente
                        """, (
                            nombre,
                            telefono,
                            correo,
                            direccion,
                            id_cliente
                        ))

                        if cursor.fetchone() is None:
                            conexion.rollback()
                            return "Cliente no encontrado", 404

                    conexion.commit()

                    return redirect(url_for(
                        "clientes",
                        resultado="cliente_actualizado"
                    ))

                except psycopg2.Error:
                    conexion.rollback()
                    app.logger.exception("Error al editar cliente")
                    error = "No se pudo actualizar el cliente."

            cliente.update({
                "nombre": nombre,
                "telefono": telefono,
                "correo": correo,
                "direccion": direccion
            })

        return render_template(
            "editar_cliente.html",
            cliente=cliente,
            error=error
        )

    finally:
        conexion.close()


# Habilitar o deshabilitar un cliente (borrado lógico)
@app.route("/clientes/<int:id_cliente>/estado", methods=["POST"])
def cambiar_estado_cliente(id_cliente):

    conexion = obtener_conexion()

    try:
        with conexion.cursor() as cursor:
            cursor.execute("""
                SELECT activo
                FROM taller.clientes
                WHERE id_cliente = %s
                FOR UPDATE
            """, (id_cliente,))

            fila = cursor.fetchone()
            if fila is None:
                conexion.rollback()
                return "Cliente no encontrado", 404

            activo_actual = fila[0]

            if activo_actual:
                cursor.execute("""
                    SELECT EXISTS (
                        SELECT 1
                        FROM taller.vehiculos v
                        JOIN taller.citas c ON c.id_vehiculo = v.id_vehiculo
                        LEFT JOIN taller.ordenes_trabajo o ON o.id_cita = c.id_cita
                        WHERE v.id_cliente = %s
                          AND (
                              c.estado IN ('PROGRAMADA', 'CONFIRMADA', 'EN_PROCESO')
                              OR o.estado IN ('ABIERTA', 'EN_PROCESO')
                          )
                    )
                """, (id_cliente,))

                if cursor.fetchone()[0]:
                    conexion.rollback()
                    return redirect(url_for(
                        "clientes",
                        resultado="tiene_pendientes"
                    ))

            nuevo_estado = not activo_actual
            cursor.execute("""
                UPDATE taller.clientes
                SET activo = %s
                WHERE id_cliente = %s
            """, (nuevo_estado, id_cliente))

        conexion.commit()
        return redirect(url_for(
            "clientes",
            resultado="habilitado" if nuevo_estado else "deshabilitado"
        ))

    except psycopg2.Error:
        conexion.rollback()
        app.logger.exception("Error al cambiar estado de cliente")
        return "No se pudo actualizar el estado del cliente", 500

    finally:
        conexion.close()


# Módulo de gestión de vehículos
@app.route("/vehiculos", methods=["GET", "POST"])
def vehiculos():

    error = None

    if request.method == "POST":

        id_cliente = request.form.get("id_cliente", "").strip()
        placa = request.form.get("placa", "").strip().upper()
        marca = request.form.get("marca", "").strip()
        modelo = request.form.get("modelo", "").strip()
        anio = request.form.get("anio", "").strip()
        vin = request.form.get("vin", "").strip().upper() or None

        if not id_cliente.isdigit() or not placa or not marca or not modelo:
            error = "Completá los campos obligatorios."

        elif anio and (
            not anio.isdigit()
            or not 1900 <= int(anio) <= 2100
        ):
            error = "Ingresá un año válido."

        elif vin and len(vin) != 17:
            error = "El VIN debe contener 17 caracteres."

        else:
            conexion = obtener_conexion()

            try:
                with conexion.cursor() as cursor:
                    cursor.execute("""
                        INSERT INTO taller.vehiculos
                        (id_cliente, placa, marca, modelo, anio, vin)
                        VALUES (%s, %s, %s, %s, %s, %s)
                    """, (
                        int(id_cliente),
                        placa,
                        marca,
                        modelo,
                        int(anio) if anio else None,
                        vin
                    ))

                conexion.commit()

                return redirect(url_for("vehiculos"))

            except psycopg2.errors.UniqueViolation:
                conexion.rollback()
                error = "La placa o el VIN ya están registrados."

            except psycopg2.Error:
                conexion.rollback()
                app.logger.exception("Error al registrar vehículo")
                error = "No se pudo registrar el vehículo."

            finally:
                conexion.close()

    conexion = obtener_conexion()

    try:
        with conexion.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            # Clientes activos para el formulario
            cursor.execute("""
                SELECT id_cliente, nombre
                FROM taller.clientes
                WHERE activo = TRUE
                ORDER BY nombre;
            """)

            lista_clientes = cursor.fetchall()

            # Vehículos registrados
            cursor.execute("""
                SELECT
                    v.id_vehiculo,
                    v.placa,
                    v.marca,
                    v.modelo,
                    v.anio,
                    v.vin,
                    v.activo,
                    c.nombre AS propietario
                FROM taller.vehiculos v
                JOIN taller.clientes c
                    ON v.id_cliente = c.id_cliente
                ORDER BY v.activo DESC, v.id_vehiculo DESC;
            """)

            lista_vehiculos = cursor.fetchall()

    finally:
        conexion.close()

    return render_template(
        "vehiculos.html",
        vehiculos=lista_vehiculos,
        clientes=lista_clientes,
        error=error
    )


# Editar información de un vehículo
@app.route("/vehiculos/<int:id_vehiculo>/editar", methods=["GET", "POST"])
def editar_vehiculo(id_vehiculo):

    error = None
    conexion = obtener_conexion()

    try:
        with conexion.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT
                    v.id_vehiculo,
                    v.id_cliente,
                    v.placa,
                    v.marca,
                    v.modelo,
                    v.anio,
                    v.vin,
                    v.activo,
                    c.nombre AS propietario
                FROM taller.vehiculos v
                JOIN taller.clientes c
                    ON v.id_cliente = c.id_cliente
                WHERE v.id_vehiculo = %s
            """, (id_vehiculo,))

            vehiculo = cursor.fetchone()

        if vehiculo is None:
            return "Vehículo no encontrado", 404

        if request.method == "POST":

            placa = request.form.get("placa", "").strip().upper()
            marca = request.form.get("marca", "").strip()
            modelo = request.form.get("modelo", "").strip()
            anio = request.form.get("anio", "").strip()
            vin = request.form.get("vin", "").strip().upper() or None

            if not placa or not marca or not modelo:
                error = "La placa, marca y modelo son obligatorios."

            elif anio and (
                not anio.isdigit()
                or not 1900 <= int(anio) <= 2100
            ):
                error = "Ingresá un año válido."

            elif vin and len(vin) != 17:
                error = "El VIN debe contener 17 caracteres."

            else:
                try:
                    with conexion.cursor() as cursor:

                        cursor.execute("""
                            UPDATE taller.vehiculos
                            SET placa = %s,
                                marca = %s,
                                modelo = %s,
                                anio = %s,
                                vin = %s
                            WHERE id_vehiculo = %s
                            RETURNING id_vehiculo
                        """, (
                            placa,
                            marca,
                            modelo,
                            int(anio) if anio else None,
                            vin,
                            id_vehiculo
                        ))

                        if cursor.fetchone() is None:
                            conexion.rollback()
                            return "Vehículo no encontrado", 404

                    conexion.commit()

                    return redirect(url_for(
                        "vehiculos",
                        resultado="vehiculo_actualizado"
                    ))

                except psycopg2.errors.UniqueViolation:
                    conexion.rollback()
                    error = "La placa o el VIN ya están registrados."

                except psycopg2.Error:
                    conexion.rollback()
                    app.logger.exception("Error al editar vehículo")
                    error = "No se pudo actualizar el vehículo."

            vehiculo.update({
                "placa": placa,
                "marca": marca,
                "modelo": modelo,
                "anio": anio,
                "vin": vin
            })

        return render_template(
            "editar_vehiculo.html",
            vehiculo=vehiculo,
            error=error
        )

    finally:
        conexion.close()


# Habilitar o deshabilitar un vehículo (borrado lógico)
@app.route("/vehiculos/<int:id_vehiculo>/estado", methods=["POST"])
def cambiar_estado_vehiculo(id_vehiculo):

    conexion = obtener_conexion()

    try:
        with conexion.cursor() as cursor:
            cursor.execute("""
                SELECT activo
                FROM taller.vehiculos
                WHERE id_vehiculo = %s
                FOR UPDATE
            """, (id_vehiculo,))

            fila = cursor.fetchone()
            if fila is None:
                conexion.rollback()
                return "Vehículo no encontrado", 404

            activo_actual = fila[0]

            if activo_actual:
                cursor.execute("""
                    SELECT EXISTS (
                        SELECT 1
                        FROM taller.citas c
                        LEFT JOIN taller.ordenes_trabajo o ON o.id_cita = c.id_cita
                        WHERE c.id_vehiculo = %s
                          AND (
                              c.estado IN ('PROGRAMADA', 'CONFIRMADA', 'EN_PROCESO')
                              OR o.estado IN ('ABIERTA', 'EN_PROCESO')
                          )
                    )
                """, (id_vehiculo,))

                if cursor.fetchone()[0]:
                    conexion.rollback()
                    return redirect(url_for(
                        "vehiculos",
                        resultado="tiene_pendientes"
                    ))

            nuevo_estado = not activo_actual
            cursor.execute("""
                UPDATE taller.vehiculos
                SET activo = %s
                WHERE id_vehiculo = %s
            """, (nuevo_estado, id_vehiculo))

        conexion.commit()
        return redirect(url_for(
            "vehiculos",
            resultado="habilitado" if nuevo_estado else "deshabilitado"
        ))

    except psycopg2.Error:
        conexion.rollback()
        app.logger.exception("Error al cambiar estado de vehículo")
        return "No se pudo actualizar el estado del vehículo", 500

    finally:
        conexion.close()


# Módulo de agendamiento de citas
@app.route("/citas", methods=["GET", "POST"])
def gestionar_citas():

    error = None
    conexion = obtener_conexion()

    try:
        if request.method == "POST":

            id_vehiculo = request.form.get("id_vehiculo", "")
            id_mecanico = request.form.get("id_mecanico", "")
            id_bahia = request.form.get("id_bahia", "")
            fecha_texto = request.form.get("fecha", "")
            turno = request.form.get("turno", "")
            motivo = request.form.get("motivo", "").strip()

            try:
                fecha_cita = date.fromisoformat(fecha_texto)
            except ValueError:
                fecha_cita = None

            if not all([
                id_vehiculo.isdigit(),
                id_mecanico.isdigit(),
                id_bahia.isdigit(),
                fecha_cita,
                turno in ("MANANA", "TARDE")
            ]):
                error = "Completá los campos obligatorios."

            elif fecha_cita < date.today():
                error = "No se pueden agendar citas en fechas pasadas."

            elif len(motivo) > 200:
                error = "El motivo no puede superar 200 caracteres."

            else:
                try:
                    with conexion.cursor() as cursor:
                        cursor.execute("""
                            INSERT INTO taller.citas
                            (id_vehiculo, id_mecanico,
                             id_bahia, fecha, turno,
                             motivo, estado)
                            VALUES
                            (%s, %s, %s, %s, %s, %s,
                             'PROGRAMADA')
                        """, (
                            int(id_vehiculo),
                            int(id_mecanico),
                            int(id_bahia),
                            fecha_cita,
                            turno,
                            motivo or None
                        ))

                    conexion.commit()
                    return redirect(url_for("gestionar_citas"))

                except psycopg2.errors.UniqueViolation as e:
                    conexion.rollback()

                    indice = e.diag.constraint_name

                    if indice == "uq_cita_mecanico_turno":
                        error = (
                            "El mecánico ya tiene una cita "
                            "asignada en ese turno."
                        )
                    elif indice == "uq_cita_bahia_turno":
                        error = (
                            "La bahía ya está ocupada "
                            "en ese turno."
                        )
                    elif indice == "uq_cita_vehiculo_turno":
                        error = (
                            "Este vehículo ya tiene una cita "
                            "en esa fecha y turno."
                        )
                    else:
                        error = "Ya existe un registro duplicado."

                except psycopg2.Error:
                    conexion.rollback()
                    app.logger.exception("Error al registrar cita")
                    error = "No se pudo registrar la cita."

        with conexion.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT v.id_vehiculo, v.placa,
                       v.marca, v.modelo,
                       cl.nombre AS propietario
                FROM taller.vehiculos v
                JOIN taller.clientes cl
                    ON v.id_cliente = cl.id_cliente
                WHERE v.activo = TRUE
                  AND cl.activo = TRUE
                ORDER BY cl.nombre, v.placa
            """)
            vehiculos = cursor.fetchall()

            cursor.execute("""
                SELECT id_mecanico, nombre
                FROM taller.mecanicos
                WHERE activo = TRUE
                ORDER BY nombre
            """)
            mecanicos = cursor.fetchall()

            cursor.execute("""
                SELECT id_bahia, numero_bahia
                FROM taller.bahias
                WHERE activa = TRUE
                ORDER BY numero_bahia
            """)
            bahias = cursor.fetchall()

            cursor.execute("""
                SELECT
                    c.id_cita,
                    cl.nombre AS cliente,
                    v.placa,
                    m.nombre AS mecanico,
                    b.numero_bahia,
                    c.fecha,
                    c.turno,
                    c.motivo,
                    c.estado,

                    (c.fecha < CURRENT_DATE
                    AND c.estado IN ('PROGRAMADA', 'CONFIRMADA'))
                    AS vencida,

                    NOT EXISTS (
                        SELECT 1
                        FROM taller.ordenes_trabajo o
                        WHERE o.id_cita = c.id_cita
                    ) AS sin_orden

                FROM taller.citas c
                JOIN taller.vehiculos v
                    ON c.id_vehiculo = v.id_vehiculo
                JOIN taller.clientes cl
                    ON v.id_cliente = cl.id_cliente
                JOIN taller.mecanicos m
                    ON c.id_mecanico = m.id_mecanico
                JOIN taller.bahias b
                    ON c.id_bahia = b.id_bahia
                ORDER BY c.fecha DESC, c.id_cita DESC
            """)
            citas = cursor.fetchall()

        return render_template(
            "citas.html",
            vehiculos=vehiculos,
            mecanicos=mecanicos,
            bahias=bahias,
            citas=citas,
            error=error,
            hoy=date.today().isoformat()
        )

    finally:
        conexion.close()

# Cancelar una cita
@app.route("/citas/<int:id_cita>/cancelar",
           methods=["POST"])
def cancelar_cita(id_cita):

    conexion = obtener_conexion()

    try:
        with conexion.cursor() as cursor:

            # Bloquear la cita durante la operación
            cursor.execute("""
                SELECT estado
                FROM taller.citas
                WHERE id_cita = %s
                FOR UPDATE
            """, (id_cita,))

            cita = cursor.fetchone()

            if cita is None:
                conexion.rollback()
                return "Cita no encontrada", 404

            # Solo cancelar citas pendientes
            if cita[0] not in (
                "PROGRAMADA", "CONFIRMADA"
            ):
                conexion.rollback()
                return redirect(url_for(
                    "gestionar_citas",
                    resultado="no_cancelable"
                ))

            # Evitar cancelar citas con una orden creada
            cursor.execute("""
                SELECT EXISTS (
                    SELECT 1
                    FROM taller.ordenes_trabajo
                    WHERE id_cita = %s
                )
            """, (id_cita,))

            tiene_orden = cursor.fetchone()[0]

            if tiene_orden:
                conexion.rollback()
                return redirect(url_for(
                    "gestionar_citas",
                    resultado="tiene_orden"
                ))

            # Cancelación lógica: no borrar el registro
            cursor.execute("""
                UPDATE taller.citas
                SET estado = 'CANCELADA'
                WHERE id_cita = %s
            """, (id_cita,))

        conexion.commit()

        return redirect(url_for(
            "gestionar_citas",
            resultado="cancelada"
        ))

    except psycopg2.Error:
        conexion.rollback()
        app.logger.exception("Error al cancelar cita")
        return "No se pudo cancelar la cita", 500

    finally:
        conexion.close()


# Marcar una cita vencida como NO_ASISTIO
@app.route("/citas/<int:id_cita>/no-asistio", methods=["POST"])
def marcar_no_asistio(id_cita):

    conexion = obtener_conexion()

    try:
        with conexion.cursor() as cursor:

            # Bloquear la cita mientras se actualiza
            cursor.execute("""
                SELECT
                    estado,
                    fecha < CURRENT_DATE AS vencida
                FROM taller.citas
                WHERE id_cita = %s
                FOR UPDATE
            """, (id_cita,))

            cita = cursor.fetchone()

            if cita is None:
                conexion.rollback()
                return "Cita no encontrada", 404

            estado, vencida = cita

            # Solo citas pendientes con fecha pasada
            if estado not in ("PROGRAMADA", "CONFIRMADA") or not vencida:
                conexion.rollback()
                return redirect(url_for(
                    "gestionar_citas",
                    resultado="no_asistio_invalido"
                ))

            # No permitirlo si ya existe una orden
            cursor.execute("""
                SELECT EXISTS (
                    SELECT 1
                    FROM taller.ordenes_trabajo
                    WHERE id_cita = %s
                )
            """, (id_cita,))

            if cursor.fetchone()[0]:
                conexion.rollback()
                return redirect(url_for(
                    "gestionar_citas",
                    resultado="tiene_orden"
                ))

            cursor.execute("""
                UPDATE taller.citas
                SET estado = 'NO_ASISTIO'
                WHERE id_cita = %s
            """, (id_cita,))

        conexion.commit()

        return redirect(url_for(
            "gestionar_citas",
            resultado="no_asistio"
        ))

    except psycopg2.Error:
        conexion.rollback()
        app.logger.exception("Error al marcar cita como NO_ASISTIO")
        return "No se pudo actualizar la cita", 500

    finally:
        conexion.close()


# Reprogramar una cita
@app.route("/citas/<int:id_cita>/reprogramar",
           methods=["GET", "POST"])
def reprogramar_cita(id_cita):

    error = None
    conexion = obtener_conexion()

    try:
        if request.method == "POST":

            fecha_texto = request.form.get("fecha", "")
            turno = request.form.get("turno", "")
            id_mecanico = request.form.get("id_mecanico", "").strip()
            id_bahia = request.form.get("id_bahia", "").strip()

            try:
                nueva_fecha = date.fromisoformat(fecha_texto)
            except (ValueError, TypeError):
                nueva_fecha = None

            if nueva_fecha is None:
                error = "Ingresá una fecha válida."

            elif nueva_fecha < date.today():
                error = "No se permiten fechas pasadas."

            elif turno not in ("MANANA", "TARDE"):
                error = "Seleccioná un turno válido."

            elif not id_mecanico.isdigit() or not id_bahia.isdigit():
                error = "Seleccioná un mecánico y una bahía válidos."

            else:
                try:
                    with conexion.cursor() as cursor:

                        # Bloquear la cita
                        cursor.execute("""
                            SELECT estado
                            FROM taller.citas
                            WHERE id_cita = %s
                            FOR UPDATE
                        """, (id_cita,))

                        cita_actual = cursor.fetchone()

                        if cita_actual is None:
                            conexion.rollback()
                            return "Cita no encontrada", 404

                        if cita_actual[0] not in (
                            "PROGRAMADA", "CONFIRMADA"
                        ):
                            error = (
                                "Esta cita no puede reprogramarse."
                            )

                        else:
                            # Revisar si ya existe orden de trabajo
                            cursor.execute("""
                                SELECT EXISTS (
                                    SELECT 1
                                    FROM taller.ordenes_trabajo
                                    WHERE id_cita = %s
                                )
                            """, (id_cita,))

                            tiene_orden = cursor.fetchone()[0]

                            if tiene_orden:
                                error = (
                                    "No se puede reprogramar una "
                                    "cita con orden de trabajo."
                                )

                            else:
                                # Actualizar fecha, turno, mecánico y bahía
                                cursor.execute("""
                                    UPDATE taller.citas
                                    SET fecha = %s,
                                        turno = %s,
                                        id_mecanico = %s,
                                        id_bahia = %s
                                    WHERE id_cita = %s
                                """, (
                                    nueva_fecha,
                                    turno,
                                    int(id_mecanico),
                                    int(id_bahia),
                                    id_cita
                                ))

                    if error:
                        conexion.rollback()
                    else:
                        conexion.commit()

                        return redirect(url_for(
                            "gestionar_citas",
                            resultado="reprogramada"
                        ))

                except psycopg2.errors.UniqueViolation as e:
                    conexion.rollback()

                    indice = e.diag.constraint_name

                    if indice == "uq_cita_mecanico_turno":
                        error = (
                            "El mecánico ya tiene otra cita "
                            "en esa fecha y turno."
                        )

                    elif indice == "uq_cita_bahia_turno":
                        error = (
                            "La bahía ya está ocupada "
                            "en esa fecha y turno."
                        )

                    elif indice == "uq_cita_vehiculo_turno":
                        error = (
                            "Este vehículo ya tiene otra cita "
                            "en esa fecha y turno."
                        )

                    else:
                        error = (
                            "Existe un conflicto con otra cita."
                        )

                except psycopg2.Error:
                    conexion.rollback()
                    app.logger.exception(
                        "Error al reprogramar cita"
                    )
                    error = "No se pudo reprogramar la cita."

        # Consultar la cita para mostrar el formulario
        with conexion.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT
                    c.id_cita,
                    c.fecha,
                    c.turno,
                    c.estado,
                    c.id_mecanico,
                    c.id_bahia,
                    cl.nombre AS cliente,
                    v.placa,
                    v.marca,
                    v.modelo,
                    m.nombre AS mecanico,
                    b.numero_bahia
                FROM taller.citas c
                JOIN taller.vehiculos v
                    ON c.id_vehiculo = v.id_vehiculo
                JOIN taller.clientes cl
                    ON v.id_cliente = cl.id_cliente
                JOIN taller.mecanicos m
                    ON c.id_mecanico = m.id_mecanico
                JOIN taller.bahias b
                    ON c.id_bahia = b.id_bahia
                WHERE c.id_cita = %s
            """, (id_cita,))

            cita = cursor.fetchone()

            cursor.execute("""
                SELECT id_mecanico, nombre
                FROM taller.mecanicos
                WHERE activo = TRUE
                ORDER BY nombre
            """)
            mecanicos = cursor.fetchall()

            cursor.execute("""
                SELECT id_bahia, numero_bahia
                FROM taller.bahias
                WHERE activa = TRUE
                ORDER BY numero_bahia
            """)
            bahias = cursor.fetchall()

        if cita is None:
            return "Cita no encontrada", 404

        if cita["estado"] not in (
            "PROGRAMADA", "CONFIRMADA"
        ):
            return redirect(url_for(
                "gestionar_citas",
                resultado="no_reprogramable"
            ))

        # Conservar datos ingresados cuando existe error
        if request.method == "POST":
            fecha_seleccionada = request.form.get(
                "fecha", ""
            )
            turno_seleccionado = request.form.get(
                "turno", ""
            )
            mecanico_seleccionado = request.form.get(
                "id_mecanico", str(cita["id_mecanico"])
            )
            bahia_seleccionada = request.form.get(
                "id_bahia", str(cita["id_bahia"])
            )
        else:
            fecha_seleccionada = cita["fecha"].isoformat()
            turno_seleccionado = cita["turno"]
            mecanico_seleccionado = str(cita["id_mecanico"])
            bahia_seleccionada = str(cita["id_bahia"])

        return render_template(
            "reprogramar_cita.html",
            cita=cita,
            mecanicos=mecanicos,
            bahias=bahias,
            error=error,
            fecha_seleccionada=fecha_seleccionada,
            turno_seleccionado=turno_seleccionado,
            mecanico_seleccionado=mecanico_seleccionado,
            bahia_seleccionada=bahia_seleccionada,
            hoy=date.today().isoformat()
        )

    finally:
        conexion.close()


# Módulo de órdenes de trabajo
@app.route("/ordenes", methods=["GET", "POST"])
def gestionar_ordenes():

    error = None
    conexion = obtener_conexion()

    try:
        if request.method == "POST":

            id_cita = request.form.get("id_cita", "").strip()
            kilometraje = request.form.get(
                "kilometraje", ""
            ).strip()
            diagnostico = request.form.get(
                "diagnostico", ""
            ).strip()
            observaciones = request.form.get(
                "observaciones", ""
            ).strip()

            if not id_cita.isdigit():
                error = "Seleccioná una cita válida."

            elif (not kilometraje.isdigit()
                  or int(kilometraje) > 2147483647):
                error = "Ingresá un kilometraje válido."

            elif not diagnostico:
                error = "El diagnóstico es obligatorio."

            else:
                try:
                    with conexion.cursor() as cursor:

                        # Bloquear la cita durante el registro
                        cursor.execute("""
                            SELECT fecha, estado
                            FROM taller.citas
                            WHERE id_cita = %s
                            FOR UPDATE
                        """, (int(id_cita),))

                        cita = cursor.fetchone()

                        if cita is None:
                            error = "La cita no existe."

                        elif cita[1] not in (
                            "PROGRAMADA", "CONFIRMADA"
                        ):
                            error = (
                                "Esta cita no está disponible "
                                "para generar una orden."
                            )

                        elif cita[0] > date.today():
                            error = (
                                "No se puede recibir un vehículo "
                                "antes de la fecha de su cita."
                            )

                        else:
                            # Crear la orden
                            cursor.execute("""
                                INSERT INTO taller.ordenes_trabajo
                                (id_cita, kilometraje_entrada,
                                 diagnostico, observaciones,
                                 estado)
                                VALUES (%s, %s, %s, %s, 'ABIERTA')
                            """, (
                                int(id_cita),
                                int(kilometraje),
                                diagnostico,
                                observaciones or None
                            ))

                            # Actualizar el estado de la cita
                            cursor.execute("""
                                UPDATE taller.citas
                                SET estado = 'EN_PROCESO'
                                WHERE id_cita = %s
                            """, (int(id_cita),))

                    if error:
                        conexion.rollback()
                    else:
                        conexion.commit()
                        return redirect(
                            url_for("gestionar_ordenes")
                        )

                except psycopg2.errors.UniqueViolation:
                    conexion.rollback()
                    error = (
                        "Esta cita ya tiene una orden "
                        "de trabajo registrada."
                    )

                except psycopg2.Error:
                    conexion.rollback()
                    app.logger.exception(
                        "Error al registrar orden"
                    )
                    error = "No se pudo registrar la orden."

        with conexion.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            # Citas disponibles para recibir vehículos
            cursor.execute("""
                SELECT
                    c.id_cita,
                    c.fecha,
                    cl.nombre AS cliente,
                    v.placa,
                    v.marca,
                    v.modelo
                FROM taller.citas c
                JOIN taller.vehiculos v
                    ON c.id_vehiculo = v.id_vehiculo
                JOIN taller.clientes cl
                    ON v.id_cliente = cl.id_cliente
                WHERE c.estado IN (
                    'PROGRAMADA', 'CONFIRMADA'
                )
                  AND c.fecha <= CURRENT_DATE
                  AND NOT EXISTS (
                      SELECT 1
                      FROM taller.ordenes_trabajo o
                      WHERE o.id_cita = c.id_cita
                  )
                ORDER BY c.fecha DESC, c.id_cita DESC
            """)

            citas_disponibles = cursor.fetchall()

            # Catálogos para ingreso sin cita (Walk-in)
            cursor.execute("""
                SELECT v.id_vehiculo, v.placa,
                       v.marca, v.modelo,
                       cl.nombre AS propietario
                FROM taller.vehiculos v
                JOIN taller.clientes cl
                    ON v.id_cliente = cl.id_cliente
                WHERE v.activo = TRUE
                  AND cl.activo = TRUE
                ORDER BY cl.nombre, v.placa
            """)
            vehiculos_activos = cursor.fetchall()

            cursor.execute("""
                SELECT id_mecanico, nombre
                FROM taller.mecanicos
                WHERE activo = TRUE
                ORDER BY nombre
            """)
            mecanicos = cursor.fetchall()

            cursor.execute("""
                SELECT id_bahia, numero_bahia
                FROM taller.bahias
                WHERE activa = TRUE
                ORDER BY numero_bahia
            """)
            bahias = cursor.fetchall()

            # Listar órdenes de trabajo existentes
            cursor.execute("""
                SELECT
                    o.id_orden,
                    cl.nombre AS cliente,
                    v.placa,
                    v.marca,
                    v.modelo,
                    o.fecha_recepcion,
                    o.kilometraje_entrada,
                    o.diagnostico,
                    o.estado
                FROM taller.ordenes_trabajo o
                JOIN taller.citas c
                    ON o.id_cita = c.id_cita
                JOIN taller.vehiculos v
                    ON c.id_vehiculo = v.id_vehiculo
                JOIN taller.clientes cl
                    ON v.id_cliente = cl.id_cliente
                ORDER BY o.id_orden DESC
            """)

            ordenes = cursor.fetchall()

        turno_actual = "MANANA" if datetime.now().hour < 12 else "TARDE"

        return render_template(
            "ordenes.html",
            citas_disponibles=citas_disponibles,
            vehiculos_activos=vehiculos_activos,
            mecanicos=mecanicos,
            bahias=bahias,
            turno_actual=turno_actual,
            ordenes=ordenes,
            error=error
        )

    finally:
        conexion.close()


# Recepción sin cita (Walk-in) en una sola transacción atómica
@app.route("/ordenes/sin-cita", methods=["POST"])
def orden_sin_cita():

    id_vehiculo = request.form.get("id_vehiculo", "").strip()
    id_mecanico = request.form.get("id_mecanico", "").strip()
    id_bahia = request.form.get("id_bahia", "").strip()
    turno = request.form.get("turno", "").strip()
    kilometraje = request.form.get("kilometraje", "").strip()
    diagnostico = request.form.get("diagnostico", "").strip()
    observaciones = request.form.get("observaciones", "").strip()

    if not all([
        id_vehiculo.isdigit(),
        id_mecanico.isdigit(),
        id_bahia.isdigit(),
        turno in ("MANANA", "TARDE"),
        kilometraje.isdigit(),
        diagnostico
    ]) or int(kilometraje) > 2147483647:
        return redirect(url_for(
            "gestionar_ordenes",
            resultado="datos_invalidos",
            modo="sin_cita"
        ))

    conexion = obtener_conexion()

    try:
        with conexion.cursor() as cursor:
            # Verificar que vehículo y propietario sigan activos
            cursor.execute("""
                SELECT v.activo AND cl.activo
                FROM taller.vehiculos v
                JOIN taller.clientes cl ON v.id_cliente = cl.id_cliente
                WHERE v.id_vehiculo = %s
            """, (int(id_vehiculo),))

            fila = cursor.fetchone()
            if not fila or not fila[0]:
                conexion.rollback()
                return redirect(url_for(
                    "gestionar_ordenes",
                    resultado="vehiculo_inactivo",
                    modo="sin_cita"
                ))

            # 1. Crear la cita del día directamente EN_PROCESO
            cursor.execute("""
                INSERT INTO taller.citas
                (id_vehiculo, id_mecanico, id_bahia,
                 fecha, turno, motivo, estado)
                VALUES (%s, %s, %s, CURRENT_DATE, %s, %s, 'EN_PROCESO')
                RETURNING id_cita
            """, (
                int(id_vehiculo),
                int(id_mecanico),
                int(id_bahia),
                turno,
                "Ingreso sin cita (Walk-in)"
            ))

            id_cita = cursor.fetchone()[0]

            # 2. Crear la orden de trabajo vinculada
            cursor.execute("""
                INSERT INTO taller.ordenes_trabajo
                (id_cita, kilometraje_entrada,
                 diagnostico, observaciones, estado)
                VALUES (%s, %s, %s, %s, 'ABIERTA')
                RETURNING id_orden
            """, (
                id_cita,
                int(kilometraje),
                diagnostico,
                observaciones or None
            ))

            id_orden = cursor.fetchone()[0]

        conexion.commit()
        return redirect(url_for("detalle_orden", id_orden=id_orden))

    except psycopg2.errors.UniqueViolation as e:
        conexion.rollback()
        indice = e.diag.constraint_name
        if indice == "uq_cita_mecanico_turno":
            codigo = "mecanico_ocupado"
        elif indice == "uq_cita_bahia_turno":
            codigo = "bahia_ocupada"
        elif indice == "uq_cita_vehiculo_turno":
            codigo = "vehiculo_ocupado"
        else:
            codigo = "conflicto_horario"
        return redirect(url_for(
            "gestionar_ordenes",
            resultado=codigo,
            modo="sin_cita"
        ))

    except psycopg2.Error:
        conexion.rollback()
        app.logger.exception("Error al registrar orden sin cita")
        return redirect(url_for(
            "gestionar_ordenes",
            resultado="error_sin_cita",
            modo="sin_cita"
        ))

    finally:
        conexion.close()


# Detalle de servicios y repuestos por orden
@app.route("/ordenes/<int:id_orden>/detalle",
           methods=["GET", "POST"])
def detalle_orden(id_orden):

    error = None
    conexion = obtener_conexion()

    try:
        if request.method == "POST":

            tipo = request.form.get("tipo", "")
            id_elemento = request.form.get(
                "id_elemento", ""
            ).strip()
            cantidad = request.form.get(
                "cantidad", ""
            ).strip()

            if tipo not in ("servicio", "repuesto"):
                error = "Seleccioná una operación válida."

            elif (
                not id_elemento.isdigit()
                or int(id_elemento) <= 0
                or not cantidad.isdigit()
                or int(cantidad) <= 0
                or int(cantidad) > 2147483647
            ):
                error = "Seleccioná un elemento y una cantidad válida."

            else:
                try:
                    with conexion.cursor(
                        cursor_factory=RealDictCursor
                    ) as cursor:

                        # Verificar estado y bloquear la orden
                        cursor.execute("""
                            SELECT estado
                            FROM taller.ordenes_trabajo
                            WHERE id_orden = %s
                            FOR UPDATE
                        """, (id_orden,))

                        orden_actual = cursor.fetchone()

                        if orden_actual is None:
                            error = "La orden no existe."

                        elif orden_actual["estado"] not in (
                            "ABIERTA", "EN_PROCESO"
                        ):
                            error = (
                                "No se pueden agregar elementos "
                                "a una orden cerrada."
                            )

                        elif tipo == "servicio":

                            # Consultar precio en la BD
                            cursor.execute("""
                                SELECT id_servicio, precio_base
                                FROM taller.servicios
                                WHERE id_servicio = %s
                                  AND activo = TRUE
                            """, (int(id_elemento),))

                            servicio = cursor.fetchone()

                            if servicio is None:
                                error = "Servicio no disponible."

                            else:
                                cursor.execute("""
                                    INSERT INTO taller.detalle_servicios
                                    (id_orden, id_servicio,
                                     cantidad, precio_aplicado)
                                    VALUES (%s, %s, %s, %s)
                                """, (
                                    id_orden,
                                    servicio["id_servicio"],
                                    int(cantidad),
                                    servicio["precio_base"]
                                ))

                        elif tipo == "repuesto":

                            # Consultar precio en la BD
                            cursor.execute("""
                                SELECT id_repuesto, precio_unitario
                                FROM taller.repuestos
                                WHERE id_repuesto = %s
                            """, (int(id_elemento),))

                            repuesto = cursor.fetchone()

                            if repuesto is None:
                                error = "Repuesto no disponible."

                            else:
                                cursor.execute("""
                                    INSERT INTO taller.detalle_repuestos
                                    (id_orden, id_repuesto,
                                     cantidad, precio_aplicado)
                                    VALUES (%s, %s, %s, %s)
                                """, (
                                    id_orden,
                                    repuesto["id_repuesto"],
                                    int(cantidad),
                                    repuesto["precio_unitario"]
                                ))

                    if error:
                        conexion.rollback()
                    else:
                        conexion.commit()
                        return redirect(
                            url_for(
                                "detalle_orden",
                                id_orden=id_orden
                            )
                        )

                except psycopg2.errors.UniqueViolation:
                    conexion.rollback()
                    error = (
                        "Este servicio o repuesto ya está "
                        "registrado en la orden."
                    )

                except psycopg2.Error as e:
                    conexion.rollback()

                    if (
                        e.pgcode == "P0001"
                        and "Stock insuficiente" in str(e)
                    ):
                        error = (
                            "No hay suficientes unidades "
                            "de ese repuesto en inventario."
                        )
                    else:
                        app.logger.exception(
                            "Error al agregar detalle"
                        )
                        error = "No se pudo guardar el registro."

        with conexion.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            # Datos generales de la orden
            cursor.execute("""
                SELECT
                    o.id_orden,
                    o.estado,
                    o.diagnostico,
                    o.kilometraje_entrada,
                    cl.nombre AS cliente,
                    v.placa,
                    v.marca,
                    v.modelo
                FROM taller.ordenes_trabajo o
                JOIN taller.citas c
                    ON o.id_cita = c.id_cita
                JOIN taller.vehiculos v
                    ON c.id_vehiculo = v.id_vehiculo
                JOIN taller.clientes cl
                    ON v.id_cliente = cl.id_cliente
                WHERE o.id_orden = %s
            """, (id_orden,))

            orden = cursor.fetchone()

            if orden is None:
                return "Orden no encontrada", 404

            # Catálogo de servicios activos
            cursor.execute("""
                SELECT id_servicio, nombre, precio_base
                FROM taller.servicios
                WHERE activo = TRUE
                ORDER BY nombre
            """)
            servicios = cursor.fetchall()

            # Repuestos disponibles
            cursor.execute("""
                SELECT
                    id_repuesto,
                    nombre,
                    precio_unitario,
                    stock
                FROM taller.repuestos
                WHERE stock > 0
                  AND activo = TRUE
                ORDER BY nombre
            """)
            repuestos = cursor.fetchall()

            # Servicios de esta orden
            cursor.execute("""
                SELECT
                    d.id_detalle_servicio,
                    s.nombre,
                    d.cantidad,
                    d.precio_aplicado,
                    d.cantidad * d.precio_aplicado
                        AS subtotal
                FROM taller.detalle_servicios d
                JOIN taller.servicios s
                    ON d.id_servicio = s.id_servicio
                WHERE d.id_orden = %s
                ORDER BY d.id_detalle_servicio
            """, (id_orden,))
            detalle_servicios = cursor.fetchall()

            # Repuestos de esta orden
            cursor.execute("""
                SELECT
                    d.id_detalle_repuesto,
                    r.nombre,
                    r.stock,
                    d.cantidad,
                    d.precio_aplicado,
                    d.cantidad * d.precio_aplicado
                        AS subtotal
                FROM taller.detalle_repuestos d
                JOIN taller.repuestos r
                    ON d.id_repuesto = r.id_repuesto
                WHERE d.id_orden = %s
                ORDER BY d.id_detalle_repuesto
            """, (id_orden,))
            detalle_repuestos = cursor.fetchall()

            # Totales de la reparación
            cursor.execute("""
                SELECT
                    COALESCE((
                        SELECT SUM(
                            cantidad * precio_aplicado
                        )
                        FROM taller.detalle_servicios
                        WHERE id_orden = %s
                    ), 0) AS total_servicios,

                    COALESCE((
                        SELECT SUM(
                            cantidad * precio_aplicado
                        )
                        FROM taller.detalle_repuestos
                        WHERE id_orden = %s
                    ), 0) AS total_repuestos
            """, (id_orden, id_orden))

            totales = cursor.fetchone()

            # Consultar si la orden tiene documento emitido
            cursor.execute("""
                SELECT
                    id_factura,
                    numero_interno,
                    estado
                FROM taller.facturas
                WHERE id_orden = %s
            """, (id_orden,))

            factura_emitida = cursor.fetchone()


        return render_template(
            "detalle_orden.html",
            orden=orden,
            servicios=servicios,
            repuestos=repuestos,
            detalle_servicios=detalle_servicios,
            detalle_repuestos=detalle_repuestos,
            totales=totales,
            error=error,
            factura_emitida=factura_emitida
        )

    finally:
        conexion.close()


# Actualizar cantidad de un servicio o repuesto (sin eliminar registros)
@app.route("/ordenes/<int:id_orden>/detalle/actualizar", methods=["POST"])
def actualizar_detalle_orden(id_orden):

    tipo = request.form.get("tipo", "")
    id_detalle = request.form.get("id_detalle", "").strip()
    cantidad = request.form.get("cantidad", "").strip()

    if (
        tipo not in ("servicio", "repuesto")
        or not id_detalle.isdigit()
        or not cantidad.isdigit()
        or int(cantidad) <= 0
        or int(cantidad) > 999
    ):
        return redirect(url_for(
            "detalle_orden",
            id_orden=id_orden,
            resultado="cantidad_invalida"
        ))

    conexion = obtener_conexion()

    try:
        with conexion.cursor() as cursor:
            cursor.execute("""
                SELECT estado
                FROM taller.ordenes_trabajo
                WHERE id_orden = %s
                FOR UPDATE
            """, (id_orden,))

            orden = cursor.fetchone()
            if orden is None:
                conexion.rollback()
                return "Orden no encontrada", 404

            if orden[0] not in ("ABIERTA", "EN_PROCESO"):
                conexion.rollback()
                return redirect(url_for(
                    "detalle_orden",
                    id_orden=id_orden,
                    resultado="orden_cerrada"
                ))

            if tipo == "servicio":
                cursor.execute("""
                    UPDATE taller.detalle_servicios
                    SET cantidad = %s
                    WHERE id_detalle_servicio = %s
                      AND id_orden = %s
                """, (int(cantidad), int(id_detalle), id_orden))
            else:
                cursor.execute("""
                    UPDATE taller.detalle_repuestos
                    SET cantidad = %s
                    WHERE id_detalle_repuesto = %s
                      AND id_orden = %s
                """, (int(cantidad), int(id_detalle), id_orden))

        conexion.commit()
        return redirect(url_for(
            "detalle_orden",
            id_orden=id_orden,
            resultado="actualizado"
        ))

    except psycopg2.Error as e:
        conexion.rollback()
        if e.pgcode == "P0001" and "Stock insuficiente" in str(e):
            return redirect(url_for(
                "detalle_orden",
                id_orden=id_orden,
                resultado="stock_insuficiente"
            ))
        app.logger.exception("Error al actualizar cantidad en detalle")
        return redirect(url_for(
            "detalle_orden",
            id_orden=id_orden,
            resultado="error_actualizar"
        ))

    finally:
        conexion.close()


# Finalizar una reparación
@app.route("/ordenes/<int:id_orden>/finalizar",
           methods=["POST"])
def finalizar_orden(id_orden):

    conexion = obtener_conexion()

    try:
        with conexion.cursor() as cursor:

            # Bloquear la orden y su cita para evitar
            # modificaciones simultáneas
            cursor.execute("""
                SELECT
                    o.estado,
                    c.estado,
                    o.id_cita
                FROM taller.ordenes_trabajo o
                JOIN taller.citas c
                    ON o.id_cita = c.id_cita
                WHERE o.id_orden = %s
                FOR UPDATE OF o, c
            """, (id_orden,))

            resultado = cursor.fetchone()

            if resultado is None:
                conexion.rollback()
                return "Orden no encontrada", 404

            estado_orden, estado_cita, id_cita = resultado

            if (estado_orden not in ("ABIERTA", "EN_PROCESO")
                    or estado_cita != "EN_PROCESO"):
                conexion.rollback()
                return redirect(url_for(
                    "gestionar_ordenes",
                    resultado="estado_invalido"
                ))

            # Verificar que tenga servicios o repuestos
            cursor.execute("""
                SELECT
                    EXISTS (
                        SELECT 1
                        FROM taller.detalle_servicios
                        WHERE id_orden = %s
                    )
                    OR
                    EXISTS (
                        SELECT 1
                        FROM taller.detalle_repuestos
                        WHERE id_orden = %s
                    )
            """, (id_orden, id_orden))

            tiene_detalle = cursor.fetchone()[0]

            if not tiene_detalle:
                conexion.rollback()
                return redirect(url_for(
                    "gestionar_ordenes",
                    resultado="sin_detalle"
                ))

            # Finalizar la reparación
            cursor.execute("""
                UPDATE taller.ordenes_trabajo
                SET estado = 'FINALIZADA'
                WHERE id_orden = %s
            """, (id_orden,))

            # Completar la cita asociada
            cursor.execute("""
                UPDATE taller.citas
                SET estado = 'COMPLETADA'
                WHERE id_cita = %s
            """, (id_cita,))

        # Guardar ambos cambios juntos
        conexion.commit()

        return redirect(url_for(
            "gestionar_ordenes",
            resultado="finalizada"
        ))

    except psycopg2.Error:
        conexion.rollback()
        app.logger.exception("Error al finalizar orden")
        return "No se pudo finalizar la reparación", 500

    finally:
        conexion.close()


# Generar detalle de cobro en PDF
@app.route("/ordenes/<int:id_orden>/pdf")
def generar_detalle_pdf(id_orden):

    conexion = obtener_conexion()

    try:
        with conexion.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            # Información de la orden y del cliente
            cursor.execute("""
                SELECT
                    o.id_orden,
                    o.fecha_recepcion,
                    o.estado,
                    o.diagnostico,
                    o.kilometraje_entrada,
                    cl.nombre AS cliente,
                    cl.telefono,
                    v.placa,
                    v.marca,
                    v.modelo
                FROM taller.ordenes_trabajo o
                JOIN taller.citas c
                    ON o.id_cita = c.id_cita
                JOIN taller.vehiculos v
                    ON c.id_vehiculo = v.id_vehiculo
                JOIN taller.clientes cl
                    ON v.id_cliente = cl.id_cliente
                WHERE o.id_orden = %s
            """, (id_orden,))

            orden = cursor.fetchone()

            if orden is None:
                return "Orden no encontrada", 404

            # Servicios
            cursor.execute("""
                SELECT
                    s.nombre,
                    d.cantidad,
                    d.precio_aplicado,
                    d.cantidad * d.precio_aplicado
                        AS subtotal
                FROM taller.detalle_servicios d
                JOIN taller.servicios s
                    ON d.id_servicio = s.id_servicio
                WHERE d.id_orden = %s
                ORDER BY s.nombre
            """, (id_orden,))

            servicios = cursor.fetchall()

            # Repuestos
            cursor.execute("""
                SELECT
                    r.nombre,
                    d.cantidad,
                    d.precio_aplicado,
                    d.cantidad * d.precio_aplicado
                        AS subtotal
                FROM taller.detalle_repuestos d
                JOIN taller.repuestos r
                    ON d.id_repuesto = r.id_repuesto
                WHERE d.id_orden = %s
                ORDER BY r.nombre
            """, (id_orden,))

            repuestos = cursor.fetchall()

            # Pagos registrados
            cursor.execute("""
                SELECT
                    fecha_pago,
                    monto,
                    metodo_pago
                FROM taller.pagos
                WHERE id_orden = %s
                ORDER BY fecha_pago
            """, (id_orden,))

            pagos = cursor.fetchall()

    finally:
        conexion.close()

    # Calcular totales
    total_servicios = sum(
        (s["subtotal"] for s in servicios),
        Decimal("0.00")
    )

    total_repuestos = sum(
        (r["subtotal"] for r in repuestos),
        Decimal("0.00")
    )

    total_pagado = sum(
        (p["monto"] for p in pagos),
        Decimal("0.00")
    )

    total = total_servicios + total_repuestos
    saldo = total - total_pagado

    def moneda(valor):
        return f"L {valor:,.2f}"

    # Construir el PDF en memoria
    buffer = BytesIO()

    documento = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40
    )

    estilos = getSampleStyleSheet()
    contenido = []

    contenido.append(encabezado_taller_pdf(estilos))

    contenido.append(Paragraph(
        "DETALLE DE COBRO - DOCUMENTO NO FISCAL",
        estilos["Heading3"]
    ))

    contenido.append(Spacer(1, 20))

    contenido.append(Paragraph(
        f"<b>Orden:</b> #{orden['id_orden']}",
        estilos["Normal"]
    ))

    contenido.append(Paragraph(
        f"<b>Cliente:</b> {escape(orden['cliente'])}",
        estilos["Normal"]
    ))

    contenido.append(Paragraph(
        f"<b>Teléfono:</b> {escape(orden['telefono'] or '-')}",
        estilos["Normal"]
    ))

    vehiculo = (
        f"{orden['marca']} {orden['modelo']} "
        f"({orden['placa']})"
    )

    contenido.append(Paragraph(
        f"<b>Vehículo:</b> {escape(vehiculo)}",
        estilos["Normal"]
    ))

    contenido.append(Paragraph(
        f"<b>Kilometraje:</b> "
        f"{orden['kilometraje_entrada']} km",
        estilos["Normal"]
    ))

    contenido.append(Paragraph(
        f"<b>Estado:</b> {orden['estado']}",
        estilos["Normal"]
    ))

    contenido.append(Spacer(1, 15))

    contenido.append(Paragraph(
        "Diagnóstico",
        estilos["Heading3"]
    ))

    contenido.append(Paragraph(
        escape(orden["diagnostico"] or "Sin diagnóstico"),
        estilos["Normal"]
    ))

    contenido.append(Spacer(1, 15))

    # Crear tablas de detalle
    def agregar_tabla(titulo, registros):

        contenido.append(Paragraph(
            titulo,
            estilos["Heading3"]
        ))

        filas = [
            ["Concepto", "Cant.", "Precio", "Subtotal"]
        ]

        for item in registros:
            filas.append([
                Paragraph(
                    escape(item["nombre"]),
                    estilos["BodyText"]
                ),
                str(item["cantidad"]),
                moneda(item["precio_aplicado"]),
                moneda(item["subtotal"])
            ])

        if not registros:
            filas.append([
                "Sin registros", "", "", ""
            ])

        tabla = Table(
            filas,
            colWidths=[230, 55, 90, 105],
            repeatRows=1
        )

        tabla.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#20344D")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 8)
        ]))

        contenido.append(tabla)
        contenido.append(Spacer(1, 15))

    agregar_tabla("Servicios realizados", servicios)
    agregar_tabla("Repuestos utilizados", repuestos)

    # Resumen financiero
    contenido.append(Paragraph(
        "Resumen financiero",
        estilos["Heading3"]
    ))

    resumen = [
        ["Total servicios", moneda(total_servicios)],
        ["Total repuestos", moneda(total_repuestos)],
        ["Total reparación", moneda(total)],
        ["Total pagado", moneda(total_pagado)],
        ["Saldo pendiente", moneda(saldo)]
    ]

    tabla_resumen = Table(
        resumen,
        colWidths=[330, 150]
    )

    tabla_resumen.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
        ("BACKGROUND", (0, -1), (-1, -1),
         colors.HexColor("#E8EFF7")),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 9)
    ]))

    contenido.append(tabla_resumen)

    contenido.append(Spacer(1, 20))

    contenido.append(Paragraph(
        "Documento informativo. No constituye una "
        "factura fiscal autorizada.",
        estilos["Italic"]
    ))

    documento.build(contenido)

    buffer.seek(0)

    return send_file(
        buffer,
        mimetype="application/pdf",
        as_attachment=False,
        download_name=f"detalle_orden_{id_orden}.pdf"
    )


# Registrar y consultar pagos de una orden
@app.route("/ordenes/<int:id_orden>/pagos",
           methods=["GET", "POST"])
def pagos_orden(id_orden):

    error = None
    conexion = obtener_conexion()

    try:
        if request.method == "POST":

            monto_texto = request.form.get("monto", "").strip()
            metodo = request.form.get("metodo_pago", "")
            referencia = request.form.get("referencia", "").strip()

            try:
                monto = Decimal(monto_texto)
            except InvalidOperation:
                monto = None

            with conexion.cursor() as cursor:

                # Bloquear la orden durante el pago
                cursor.execute("""
                    SELECT estado
                    FROM taller.ordenes_trabajo
                    WHERE id_orden = %s
                    FOR UPDATE
                """, (id_orden,))

                fila = cursor.fetchone()

                if fila is None:
                    return "Orden no encontrada", 404

                estado = fila[0]

                # Calcular total y pagos anteriores
                cursor.execute("""
                    SELECT
                        COALESCE((
                            SELECT SUM(cantidad * precio_aplicado)
                            FROM taller.detalle_servicios
                            WHERE id_orden = %s
                        ), 0)
                        +
                        COALESCE((
                            SELECT SUM(cantidad * precio_aplicado)
                            FROM taller.detalle_repuestos
                            WHERE id_orden = %s
                        ), 0) AS total,

                        COALESCE((
                            SELECT SUM(monto)
                            FROM taller.pagos
                            WHERE id_orden = %s
                        ), 0) AS pagado
                """, (id_orden, id_orden, id_orden))

                total, pagado = cursor.fetchone()
                saldo = total - pagado

                if estado not in (
                    "ABIERTA", "EN_PROCESO", "FINALIZADA"
                ):
                    error = "Esta orden no admite nuevos pagos."

                elif monto is None or not monto.is_finite():
                    error = "Ingresá un monto válido."

                elif monto <= 0 or monto > Decimal("99999999.99"):
                    error = "El monto debe ser mayor que cero."

                elif monto.as_tuple().exponent < -2:
                    error = "Utilizá máximo dos decimales."

                elif metodo not in (
                    "EFECTIVO", "TARJETA", "TRANSFERENCIA"
                ):
                    error = "Seleccioná un método de pago."

                elif len(referencia) > 100:
                    error = "La referencia es demasiado larga."

                elif saldo <= 0:
                    error = "Esta orden ya está pagada."

                elif monto > saldo:
                    error = (
                        "El pago supera el saldo pendiente "
                        f"de L {saldo:,.2f}."
                    )

                else:
                    cursor.execute("""
                        INSERT INTO taller.pagos
                        (id_orden, monto, metodo_pago, referencia)
                        VALUES (%s, %s, %s, %s)
                    """, (
                        id_orden,
                        monto,
                        metodo,
                        referencia or None
                    ))

            if error:
                conexion.rollback()
            else:
                conexion.commit()
                return redirect(url_for(
                    "pagos_orden",
                    id_orden=id_orden,
                    guardado=1
                ))

        with conexion.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT
                    o.id_orden,
                    o.estado,
                    cl.nombre AS cliente,
                    v.placa
                FROM taller.ordenes_trabajo o
                JOIN taller.citas c
                    ON o.id_cita = c.id_cita
                JOIN taller.vehiculos v
                    ON c.id_vehiculo = v.id_vehiculo
                JOIN taller.clientes cl
                    ON v.id_cliente = cl.id_cliente
                WHERE o.id_orden = %s
            """, (id_orden,))

            orden = cursor.fetchone()

            if orden is None:
                return "Orden no encontrada", 404

            cursor.execute("""
                SELECT
                    COALESCE((
                        SELECT SUM(cantidad * precio_aplicado)
                        FROM taller.detalle_servicios
                        WHERE id_orden = %s
                    ), 0)
                    +
                    COALESCE((
                        SELECT SUM(cantidad * precio_aplicado)
                        FROM taller.detalle_repuestos
                        WHERE id_orden = %s
                    ), 0) AS total,

                    COALESCE((
                        SELECT SUM(monto)
                        FROM taller.pagos
                        WHERE id_orden = %s
                    ), 0) AS pagado
            """, (id_orden, id_orden, id_orden))

            resumen = cursor.fetchone()
            resumen["saldo"] = (
                resumen["total"] - resumen["pagado"]
            )

            cursor.execute("""
                SELECT id_pago, fecha_pago, monto,
                       metodo_pago, referencia
                FROM taller.pagos
                WHERE id_orden = %s
                ORDER BY fecha_pago DESC, id_pago DESC
            """, (id_orden,))

            lista_pagos = cursor.fetchall()

            cursor.execute("""
                SELECT id_factura, numero_interno, estado
                FROM taller.facturas
                WHERE id_orden = %s
            """, (id_orden,))

            factura_emitida = cursor.fetchone()

        return render_template(
            "pagos.html",
            orden=orden,
            resumen=resumen,
            pagos=lista_pagos,
            factura_emitida=factura_emitida,
            error=error
        )

    except psycopg2.Error:
        conexion.rollback()
        app.logger.exception("Error al procesar pago")
        return "No se pudo procesar el pago", 500

    finally:
        conexion.close()


# Entregar vehículo al cliente
@app.route("/ordenes/<int:id_orden>/entregar",
           methods=["POST"])
def entregar_vehiculo(id_orden):

    conexion = obtener_conexion()

    try:
        with conexion.cursor() as cursor:

            # Bloquear la orden durante la operación
            cursor.execute("""
                SELECT estado
                FROM taller.ordenes_trabajo
                WHERE id_orden = %s
                FOR UPDATE
            """, (id_orden,))

            orden = cursor.fetchone()

            if orden is None:
                conexion.rollback()
                return "Orden no encontrada", 404

            # Verificar que la reparación terminó
            if orden[0] != "FINALIZADA":
                conexion.rollback()
                return redirect(url_for(
                    "gestionar_ordenes",
                    resultado="no_finalizada"
                ))

            # Consultar total y pagos
            cursor.execute("""
                SELECT
                    COALESCE((
                        SELECT SUM(
                            cantidad * precio_aplicado
                        )
                        FROM taller.detalle_servicios
                        WHERE id_orden = %s
                    ), 0)
                    +
                    COALESCE((
                        SELECT SUM(
                            cantidad * precio_aplicado
                        )
                        FROM taller.detalle_repuestos
                        WHERE id_orden = %s
                    ), 0) AS total,

                    COALESCE((
                        SELECT SUM(monto)
                        FROM taller.pagos
                        WHERE id_orden = %s
                    ), 0) AS pagado
            """, (id_orden, id_orden, id_orden))

            total, pagado = cursor.fetchone()

            saldo = total - pagado

            # No entregar si falta pagar
            if total <= 0 or saldo != 0:
                conexion.rollback()
                return redirect(url_for(
                    "gestionar_ordenes",
                    resultado="pago_pendiente"
                ))

            # Registrar la entrega
            cursor.execute("""
                UPDATE taller.ordenes_trabajo
                SET estado = 'ENTREGADA',
                    fecha_entrega = CURRENT_TIMESTAMP
                WHERE id_orden = %s
            """, (id_orden,))

        conexion.commit()

        return redirect(url_for(
            "gestionar_ordenes",
            resultado="entregada"
        ))

    except psycopg2.Error:
        conexion.rollback()
        app.logger.exception(
            "Error al entregar vehículo"
        )
        return "No se pudo registrar la entrega", 500

    finally:
        conexion.close()


# Historial de mantenimiento por vehículo
@app.route("/vehiculos/<int:id_vehiculo>/historial")
def historial_vehiculo(id_vehiculo):

    conexion = obtener_conexion()

    try:
        with conexion.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            # Obtener datos del vehículo y propietario
            cursor.execute("""
                SELECT
                    v.id_vehiculo,
                    v.placa,
                    v.marca,
                    v.modelo,
                    v.anio,
                    v.vin,
                    cl.nombre AS propietario
                FROM taller.vehiculos v
                JOIN taller.clientes cl
                    ON v.id_cliente = cl.id_cliente
                WHERE v.id_vehiculo = %s
            """, (id_vehiculo,))

            vehiculo = cursor.fetchone()

            if vehiculo is None:
                return "Vehículo no encontrado", 404

            # Obtener historial y totales de reparaciones
            cursor.execute("""
                WITH servicios AS (
                    SELECT
                        d.id_orden,
                        SUM(
                            d.cantidad * d.precio_aplicado
                        ) AS total,
                        STRING_AGG(
                            s.nombre || ' (x'
                            || d.cantidad::text || ')',
                            ', ' ORDER BY s.nombre
                        ) AS descripcion
                    FROM taller.detalle_servicios d
                    JOIN taller.servicios s
                        ON d.id_servicio = s.id_servicio
                    GROUP BY d.id_orden
                ),
                repuestos AS (
                    SELECT
                        d.id_orden,
                        SUM(
                            d.cantidad * d.precio_aplicado
                        ) AS total,
                        STRING_AGG(
                            r.nombre || ' (x'
                            || d.cantidad::text || ')',
                            ', ' ORDER BY r.nombre
                        ) AS descripcion
                    FROM taller.detalle_repuestos d
                    JOIN taller.repuestos r
                        ON d.id_repuesto = r.id_repuesto
                    GROUP BY d.id_orden
                ),
                pagos AS (
                    SELECT
                        id_orden,
                        SUM(monto) AS total
                    FROM taller.pagos
                    GROUP BY id_orden
                )
                SELECT
                    o.id_orden,
                    o.fecha_recepcion,
                    o.fecha_entrega,
                    o.kilometraje_entrada,
                    o.diagnostico,
                    o.estado,
                    m.nombre AS mecanico,

                    COALESCE(
                        s.descripcion, 'Sin servicios'
                    ) AS servicios,

                    COALESCE(
                        r.descripcion, 'Sin repuestos'
                    ) AS repuestos,

                    COALESCE(s.total, 0)
                        + COALESCE(r.total, 0)
                        AS total,

                    COALESCE(p.total, 0) AS pagado,

                    COALESCE(s.total, 0)
                        + COALESCE(r.total, 0)
                        - COALESCE(p.total, 0)
                        AS saldo

                FROM taller.ordenes_trabajo o
                JOIN taller.citas c
                    ON o.id_cita = c.id_cita
                JOIN taller.mecanicos m
                    ON c.id_mecanico = m.id_mecanico

                LEFT JOIN servicios s
                    ON o.id_orden = s.id_orden

                LEFT JOIN repuestos r
                    ON o.id_orden = r.id_orden

                LEFT JOIN pagos p
                    ON o.id_orden = p.id_orden

                WHERE c.id_vehiculo = %s
                ORDER BY o.fecha_recepcion DESC,
                         o.id_orden DESC
            """, (id_vehiculo,))

            historial = cursor.fetchall()

        return render_template(
            "historial_vehiculo.html",
            vehiculo=vehiculo,
            historial=historial
        )

    finally:
        conexion.close()


# Emitir documento de cobro
@app.route("/ordenes/<int:id_orden>/emitir-documento",
           methods=["POST"])
def emitir_documento(id_orden):

    conexion = obtener_conexion()

    try:
        with conexion.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            # Verificar y bloquear la orden
            cursor.execute("""
                SELECT estado
                FROM taller.ordenes_trabajo
                WHERE id_orden = %s
                FOR UPDATE
            """, (id_orden,))

            orden = cursor.fetchone()

            if orden is None:
                conexion.rollback()
                return "Orden no encontrada", 404

            # Solo permitir órdenes terminadas
            if orden["estado"] not in (
                "FINALIZADA", "ENTREGADA"
            ):
                conexion.rollback()
                return redirect(url_for(
                    "lista_documentos",
                    resultado="estado_invalido"
                ))

            # Evitar documentos duplicados
            cursor.execute("""
                SELECT id_factura
                FROM taller.facturas
                WHERE id_orden = %s
            """, (id_orden,))

            if cursor.fetchone():
                conexion.rollback()
                return redirect(url_for(
                    "lista_documentos",
                    resultado="existente"
                ))

            # Obtener los servicios y repuestos
            cursor.execute("""
                SELECT
                    'SERVICIO' AS tipo,
                    s.nombre AS descripcion,
                    d.cantidad,
                    d.precio_aplicado AS precio_unitario
                FROM taller.detalle_servicios d
                JOIN taller.servicios s
                    ON d.id_servicio = s.id_servicio
                WHERE d.id_orden = %s

                UNION ALL

                SELECT
                    'REPUESTO' AS tipo,
                    r.nombre AS descripcion,
                    d.cantidad,
                    d.precio_aplicado AS precio_unitario
                FROM taller.detalle_repuestos d
                JOIN taller.repuestos r
                    ON d.id_repuesto = r.id_repuesto
                WHERE d.id_orden = %s

                ORDER BY tipo, descripcion
            """, (id_orden, id_orden))

            conceptos = cursor.fetchall()

            if not conceptos:
                conexion.rollback()
                return redirect(url_for(
                    "lista_documentos",
                    resultado="sin_conceptos"
                ))

            # Calcular los importes
            total_servicios = Decimal("0.00")
            total_repuestos = Decimal("0.00")

            for concepto in conceptos:

                subtotal = (
                    concepto["cantidad"]
                    * concepto["precio_unitario"]
                )

                if concepto["tipo"] == "SERVICIO":
                    total_servicios += subtotal
                else:
                    total_repuestos += subtotal

            # Obtener el siguiente número interno
            cursor.execute("""
                SELECT nextval(
                    'taller.numeracion_documentos'
                ) AS numero
            """)

            numero = cursor.fetchone()["numero"]
            numero_interno = f"COBRO-{numero:06d}"

            # Guardar encabezado del documento
            cursor.execute("""
                INSERT INTO taller.facturas
                (
                    id_orden,
                    numero_interno,
                    subtotal_servicios,
                    subtotal_repuestos,
                    impuestos,
                    estado
                )
                VALUES (%s, %s, %s, %s, 0, 'EMITIDA')
                RETURNING id_factura
            """, (
                id_orden,
                numero_interno,
                total_servicios,
                total_repuestos
            ))

            id_factura = cursor.fetchone()["id_factura"]

            # Guardar los conceptos y precios históricos
            for concepto in conceptos:

                cursor.execute("""
                    INSERT INTO taller.factura_detalle
                    (
                        id_factura,
                        tipo,
                        descripcion,
                        cantidad,
                        precio_unitario
                    )
                    VALUES (%s, %s, %s, %s, %s)
                """, (
                    id_factura,
                    concepto["tipo"],
                    concepto["descripcion"],
                    concepto["cantidad"],
                    concepto["precio_unitario"]
                ))


            # Bloquear el documento una vez completado
            cursor.execute("""
                UPDATE taller.facturas
                SET bloqueada = TRUE
                WHERE id_factura = %s
            """, (id_factura,))


        # Confirmar todas las operaciones juntas
        conexion.commit()

        return redirect(url_for(
            "lista_documentos",
            resultado="emitida"
        ))

    except psycopg2.Error:
        conexion.rollback()
        app.logger.exception(
            "Error al emitir documento"
        )
        return "No se pudo emitir el documento", 500

    finally:
        conexion.close()


# Listar documentos emitidos
@app.route("/facturas")
def lista_documentos():

    conexion = obtener_conexion()

    try:
        with conexion.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT
                    f.id_factura,
                    f.numero_interno,
                    f.fecha_emision,
                    f.estado,
                    f.total,
                    o.id_orden,
                    cl.nombre AS cliente,
                    v.placa,
                    COALESCE(p.pagado, 0) AS pagado,
                    f.total - COALESCE(p.pagado, 0)
                        AS saldo
                FROM taller.facturas f

                JOIN taller.ordenes_trabajo o
                    ON f.id_orden = o.id_orden

                JOIN taller.citas c
                    ON o.id_cita = c.id_cita

                JOIN taller.vehiculos v
                    ON c.id_vehiculo = v.id_vehiculo

                JOIN taller.clientes cl
                    ON v.id_cliente = cl.id_cliente

                LEFT JOIN (
                    SELECT id_orden, SUM(monto) AS pagado
                    FROM taller.pagos
                    GROUP BY id_orden
                ) p ON p.id_orden = o.id_orden

                ORDER BY f.id_factura DESC
            """)

            documentos = cursor.fetchall()

        return render_template(
            "facturas.html",
            documentos=documentos
        )

    finally:
        conexion.close()


# PDF de documento de cobro emitido
@app.route("/facturas/<int:id_factura>/pdf")
def pdf_documento_emitido(id_factura):

    conexion = obtener_conexion()

    try:
        with conexion.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            # Consultar documento emitido
            cursor.execute("""
                SELECT
                    f.id_factura,
                    f.numero_interno,
                    f.fecha_emision,
                    f.estado,
                    f.subtotal_servicios,
                    f.subtotal_repuestos,
                    f.impuestos,
                    f.total,
                    o.id_orden,
                    cl.nombre AS cliente,
                    cl.telefono,
                    v.placa,
                    v.marca,
                    v.modelo
                FROM taller.facturas f
                JOIN taller.ordenes_trabajo o
                    ON f.id_orden = o.id_orden
                JOIN taller.citas c
                    ON o.id_cita = c.id_cita
                JOIN taller.vehiculos v
                    ON c.id_vehiculo = v.id_vehiculo
                JOIN taller.clientes cl
                    ON v.id_cliente = cl.id_cliente
                WHERE f.id_factura = %s
            """, (id_factura,))

            factura = cursor.fetchone()

            if factura is None:
                return "Documento no encontrado", 404

            # Consultar conceptos históricos
            cursor.execute("""
                SELECT
                    tipo,
                    descripcion,
                    cantidad,
                    precio_unitario,
                    subtotal
                FROM taller.factura_detalle
                WHERE id_factura = %s
                ORDER BY id_detalle
            """, (id_factura,))

            conceptos = cursor.fetchall()

            # Consultar pagos actuales de la orden
            cursor.execute("""
                SELECT
                    COALESCE(SUM(monto), 0) AS pagado
                FROM taller.pagos
                WHERE id_orden = %s
            """, (factura["id_orden"],))

            total_pagado = cursor.fetchone()["pagado"]

    finally:
        conexion.close()

    saldo = factura["total"] - total_pagado

    def moneda(valor):
        return f"L {valor:,.2f}"

    # Crear PDF en memoria
    buffer = BytesIO()

    documento = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40
    )

    estilos = getSampleStyleSheet()
    contenido = []

    # Encabezado
    contenido.append(encabezado_taller_pdf(estilos))

    contenido.append(Paragraph(
        "DOCUMENTO INTERNO DE COBRO - NO FISCAL",
        estilos["Heading3"]
    ))

    contenido.append(Spacer(1, 18))

    # Información del documento
    datos = [
        ("Número", factura["numero_interno"]),
        ("Fecha", factura["fecha_emision"].strftime(
            "%d/%m/%Y %H:%M"
        )),
        ("Estado", factura["estado"]),
        ("Orden", str(factura["id_orden"])),
        ("Cliente", factura["cliente"]),
        ("Teléfono", factura["telefono"] or "-"),
        ("Vehículo",
         f"{factura['marca']} {factura['modelo']}"),
        ("Placa", factura["placa"])
    ]

    for etiqueta, valor in datos:
        contenido.append(Paragraph(
            f"<b>{etiqueta}:</b> {escape(str(valor))}",
            estilos["Normal"]
        ))

    contenido.append(Spacer(1, 20))

    contenido.append(Paragraph(
        "Detalle del documento",
        estilos["Heading2"]
    ))

    # Tabla de servicios y repuestos
    filas = [[
        "Descripción", "Cant.", "Precio", "Subtotal"
    ]]

    for concepto in conceptos:
        filas.append([
            Paragraph(
                escape(
                    f"{concepto['tipo']}: "
                    f"{concepto['descripcion']}"
                ),
                estilos["BodyText"]
            ),
            str(concepto["cantidad"]),
            moneda(concepto["precio_unitario"]),
            moneda(concepto["subtotal"])
        ])

    tabla = Table(
        filas,
        colWidths=[230, 50, 100, 100],
        repeatRows=1
    )

    tabla.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0),
         colors.HexColor("#20344D")),
        ("TEXTCOLOR", (0, 0), (-1, 0),
         colors.white),
        ("FONTNAME", (0, 0), (-1, 0),
         "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1),
         0.3, colors.lightgrey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8)
    ]))

    contenido.append(tabla)
    contenido.append(Spacer(1, 20))

    # Totales almacenados al emitir
    contenido.append(Paragraph(
        "Resumen financiero",
        estilos["Heading2"]
    ))

    resumen = [
        [
            "Subtotal servicios",
            moneda(factura["subtotal_servicios"])
        ],
        [
            "Subtotal repuestos",
            moneda(factura["subtotal_repuestos"])
        ],
        [
            "Impuestos",
            moneda(factura["impuestos"])
        ],
        [
            "Total emitido",
            moneda(factura["total"])
        ],
        [
            "Pagos acumulados al consultar",
            moneda(total_pagado)
        ],
        [
            "Saldo actual",
            moneda(saldo)
        ]
    ]

    tabla_resumen = Table(
        resumen,
        colWidths=[330, 150]
    )

    tabla_resumen.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1),
         0.3, colors.lightgrey),
        ("BACKGROUND", (0, 3), (-1, 3),
         colors.HexColor("#E8EFF7")),
        ("FONTNAME", (0, 3), (-1, 3),
         "Helvetica-Bold"),
        ("FONTNAME", (0, -1), (-1, -1),
         "Helvetica-Bold"),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9)
    ]))

    contenido.append(tabla_resumen)
    contenido.append(Spacer(1, 20))

    contenido.append(Paragraph(
        "Los importes emitidos son históricos. "
        "Los pagos y el saldo corresponden al "
        "momento de consulta.",
        estilos["Italic"]
    ))

    contenido.append(Spacer(1, 10))

    contenido.append(Paragraph(
        "Documento interno informativo. "
        "No constituye una factura fiscal autorizada.",
        estilos["Italic"]
    ))

    documento.build(contenido)

    buffer.seek(0)

    return send_file(
        buffer,
        mimetype="application/pdf",
        as_attachment=False,
        download_name=f"documento_{id_factura}.pdf"
    )


if __name__ == "__main__":
    app.run(debug=True)
