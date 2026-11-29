
import os
import psycopg2
from datetime import date
from flask import Flask, render_template, request, redirect, url_for
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

# Cargar las variables del archivo .env
load_dotenv()

app = Flask(__name__)


# Conexión con PostgreSQL
def obtener_conexion():
    return psycopg2.connect(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )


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
                     FROM taller.clientes) AS clientes,

                    (SELECT COUNT(*)
                     FROM taller.vehiculos) AS vehiculos,

                    (SELECT COUNT(*)
                     FROM taller.citas
                     WHERE estado = 'PROGRAMADA')
                     AS citas,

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
                WHERE c.estado = 'PROGRAMADA'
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
                    direccion
                FROM taller.clientes
                ORDER BY id_cliente DESC
            """)

            lista_clientes = cursor.fetchall()

    finally:
        conexion.close()

    return render_template(
        "clientes.html",
        clientes=lista_clientes,
        error=error
    )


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

            # Clientes para el formulario
            cursor.execute("""
                SELECT id_cliente, nombre
                FROM taller.clientes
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
                    c.nombre AS propietario
                FROM taller.vehiculos v
                JOIN taller.clientes c
                    ON v.id_cliente = c.id_cliente
                ORDER BY v.id_vehiculo DESC;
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
                    c.estado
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

        return render_template(
            "ordenes.html",
            citas_disponibles=citas_disponibles,
            ordenes=ordenes,
            error=error
        )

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
                ORDER BY nombre
            """)
            repuestos = cursor.fetchall()

            # Servicios de esta orden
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
                ORDER BY d.id_detalle_servicio
            """, (id_orden,))
            detalle_servicios = cursor.fetchall()

            # Repuestos de esta orden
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

        return render_template(
            "detalle_orden.html",
            orden=orden,
            servicios=servicios,
            repuestos=repuestos,
            detalle_servicios=detalle_servicios,
            detalle_repuestos=detalle_repuestos,
            totales=totales,
            error=error
        )

    finally:
        conexion.close()


if __name__ == "__main__":
    app.run(debug=True)
