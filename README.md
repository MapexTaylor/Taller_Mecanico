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

## Datos ficticios para demo

La carga agrega 30 clientes, 40 vehículos, 88 citas y 56 órdenes de trabajo,
además de mecánicos, bahías, servicios, repuestos, pagos y documentos de cobro.
Incluye historial de varios meses, citas próximas y vencidas, pagos parciales,
órdenes abiertas y repuestos con stock bajo. Todos los importes son ficticios.

Desde la raíz del proyecto, con PostgreSQL disponible y `.env` configurado:

```bash
# Consultar el plan sin escribir datos
.venv/bin/python database/poblar_demo.py

# Guardar la carga
.venv/bin/python database/poblar_demo.py --aplicar
```

Conserva los registros existentes y valida la carga antes de confirmar una única
transacción. Los correos `@taller.invalid`, las placas `DMO-` y los códigos
`TM-REP-` permiten reconocer los datos de prueba. Repetir el comando no los duplica
ni restablece los cambios realizados durante la demo.

## Guías del proyecto

- [Manual de Usuario para la entrega](docs/MANUAL_USUARIO.pdf).
- [Manual Técnico para la entrega](docs/MANUAL_TECNICO.pdf).
- [Guía de defensa individual](docs/GUIA_DEFENSA.pdf).
- [Revisión de las instrucciones y pendientes de la rúbrica](docs/REVISION_INSTRUCCIONES.md).
- [Guía práctica de procesos y recorrido de demo](docs/GUIA_PROCESOS.md).
- [Guía técnica de tablas, relaciones, disparadores y vistas](docs/GUIA_TECNICA_BD.md).
- [Manual organizado en PDF con ambas guías](docs/GUIAS_TALLER_MECANICO.pdf).

## Estado del proyecto

Aplicación funcional para demostración local, con manuales de usuario y técnico.
Se verificó la reconstrucción desde el esquema y desde un respaldo completo en
bases temporales. Los pendientes de funcionalidad y entrega están detallados en
[la revisión de instrucciones](docs/REVISION_INSTRUCCIONES.md).
