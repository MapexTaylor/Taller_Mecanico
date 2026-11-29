# Sistema de Gestión de Taller Mecánico

Proyecto académico de la clase de Administración de Bases de Datos.

## Descripción

Sistema web para administrar clientes, vehículos, citas, mecánicos, bahías de trabajo, órdenes de reparación, servicios, inventario de repuestos y pagos.

## Tecnologías

- Python y Flask
- PostgreSQL
- HTML y Bootstrap
- DBeaver

## Funcionalidades implementadas

- Panel administrativo con estadísticas.
- Registro y consulta de clientes.
- Registro de vehículos asociados a propietarios.
- Programación de citas.
- Prevención de citas duplicadas por mecánico y bahía.
- Registro de órdenes de trabajo y diagnósticos.
- Control automático de inventario mediante triggers de PostgreSQL.
- Consultas SQL para calcular costos y saldos.

## Instalación

1. Clonar el repositorio.
2. Crear una base de datos PostgreSQL llamada `taller_mecanico`.
3. Importar el script SQL del proyecto.
4. Crear el archivo `.env` utilizando `.env.example`.
5. Crear un entorno virtual de Python.
6. Instalar las dependencias desde `requirements.txt`.
7. Ejecutar `app.py`.

## Estado del proyecto

En desarrollo. Pendientes: pruebas del módulo de detalle de reparaciones, interfaz de pagos, actualización de estados, pruebas finales y documentación.