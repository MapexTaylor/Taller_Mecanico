"""Módulo de reportes: lee las vistas vw_* de la base de datos."""
import os
from decimal import Decimal

import psycopg2
from dotenv import load_dotenv
from flask import Blueprint, current_app, render_template
from psycopg2.extras import RealDictCursor

load_dotenv()

bp_reportes = Blueprint("reportes", __name__)


def _conexion():
    return psycopg2.connect(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )


CONSULTAS = {
    "ingresos": "SELECT * FROM taller.vw_ingresos_mensuales",
    "servicios": "SELECT * FROM taller.vw_servicios_mas_solicitados LIMIT 8",
    "repuestos": "SELECT * FROM taller.vw_repuestos_mas_usados LIMIT 8",
    "mecanicos": "SELECT * FROM taller.vw_carga_mecanicos",
    "stock_bajo": "SELECT * FROM taller.vw_repuestos_stock_bajo",
    "saldos": (
        "SELECT * FROM taller.vw_saldos_por_orden "
        "WHERE saldo > 0 ORDER BY saldo DESC"
    ),
}


@bp_reportes.route("/reportes")
def ver_reportes():
    datos = {clave: [] for clave in CONSULTAS}
    error = None

    try:
        conexion = _conexion()
    except psycopg2.Error:
        current_app.logger.exception("No se pudo conectar para reportes")
        conexion = None
        error = "No se pudo conectar con la base de datos."

    if conexion is not None:
        try:
            with conexion.cursor(cursor_factory=RealDictCursor) as cursor:
                for clave, sql in CONSULTAS.items():
                    cursor.execute(sql)
                    datos[clave] = cursor.fetchall()
        except psycopg2.Error:
            conexion.rollback()
            current_app.logger.exception("Error al consultar reportes")
            datos = {clave: [] for clave in CONSULTAS}
            error = (
                "No se pudieron leer los reportes. Verificá que las vistas "
                "vw_* y la columna stock_minimo estén creadas en la base."
            )
        finally:
            conexion.close()

    total_ingresos = sum((r["total_ingresos"] for r in datos["ingresos"]), Decimal("0"))
    saldo_pendiente = sum((r["saldo"] for r in datos["saldos"]), Decimal("0"))

    return render_template(
        "reportes.html",
        error=error,
        total_ingresos=total_ingresos,
        saldo_pendiente=saldo_pendiente,
        **datos
    )
