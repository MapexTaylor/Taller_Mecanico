--
-- PostgreSQL database dump
--

\restrict eVsTrGnuojS0Ajb14LPqzapsrt2J8d5fU4OVHb0pIpPfAlWN4l610zPfu2uQFl5

-- Dumped from database version 18.6
-- Dumped by pg_dump version 18.6

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: taller; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA taller;


--
-- Name: fn_actualizar_stock(); Type: FUNCTION; Schema: taller; Owner: -
--

CREATE FUNCTION taller.fn_actualizar_stock() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE
    diferencia INTEGER;
BEGIN

    -- CASO 1: Registrar un repuesto utilizado
    IF TG_OP = 'INSERT' THEN

        UPDATE taller.repuestos
        SET stock = stock - NEW.cantidad
        WHERE id_repuesto = NEW.id_repuesto
          AND stock >= NEW.cantidad;

        IF NOT FOUND THEN
            RAISE EXCEPTION
                'Stock insuficiente para el repuesto %',
                NEW.id_repuesto;
        END IF;

        RETURN NEW;

    -- CASO 2: Eliminar un consumo registrado
    ELSIF TG_OP = 'DELETE' THEN

        UPDATE taller.repuestos
        SET stock = stock + OLD.cantidad
        WHERE id_repuesto = OLD.id_repuesto;

        RETURN OLD;

    -- CASO 3: Modificar un consumo existente
    ELSIF TG_OP = 'UPDATE' THEN

        IF NEW.id_repuesto = OLD.id_repuesto THEN

            diferencia := NEW.cantidad - OLD.cantidad;

            IF diferencia > 0 THEN

                UPDATE taller.repuestos
                SET stock = stock - diferencia
                WHERE id_repuesto = NEW.id_repuesto
                  AND stock >= diferencia;

                IF NOT FOUND THEN
                    RAISE EXCEPTION
                        'Stock insuficiente para el repuesto %',
                        NEW.id_repuesto;
                END IF;

            ELSIF diferencia < 0 THEN

                UPDATE taller.repuestos
                SET stock = stock + ABS(diferencia)
                WHERE id_repuesto = NEW.id_repuesto;

            END IF;

        ELSE

            -- Devolver las unidades del repuesto anterior
            UPDATE taller.repuestos
            SET stock = stock + OLD.cantidad
            WHERE id_repuesto = OLD.id_repuesto;

            -- Descontar las unidades del nuevo repuesto
            UPDATE taller.repuestos
            SET stock = stock - NEW.cantidad
            WHERE id_repuesto = NEW.id_repuesto
              AND stock >= NEW.cantidad;

            IF NOT FOUND THEN
                RAISE EXCEPTION
                    'Stock insuficiente para el nuevo repuesto %',
                    NEW.id_repuesto;
            END IF;

        END IF;

        RETURN NEW;

    END IF;

    RETURN NULL;
END;
$$;


--
-- Name: fn_proteger_detalles_orden(); Type: FUNCTION; Schema: taller; Owner: -
--

CREATE FUNCTION taller.fn_proteger_detalles_orden() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_id_orden INTEGER;
BEGIN

    IF TG_OP = 'INSERT' THEN
        v_id_orden := NEW.id_orden;

    ELSIF TG_OP = 'DELETE' THEN
        v_id_orden := OLD.id_orden;

    ELSE
        -- No permitir trasladar detalles entre órdenes
        IF NEW.id_orden IS DISTINCT FROM OLD.id_orden THEN
            RAISE EXCEPTION
                'No se permite mover conceptos entre órdenes.';
        END IF;

        v_id_orden := OLD.id_orden;
    END IF;

    -- Sincronizar con la emisión de documentos
    PERFORM 1
    FROM taller.ordenes_trabajo
    WHERE id_orden = v_id_orden
    FOR UPDATE;

    -- Comprobar si existe documento asociado
    IF EXISTS (
        SELECT 1
        FROM taller.facturas
        WHERE id_orden = v_id_orden
    ) THEN

        RAISE EXCEPTION
            'La orden ya tiene un documento emitido. No se permiten cambios.';
    END IF;

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;

    RETURN NEW;
END;
$$;


--
-- Name: fn_proteger_factura_detalle(); Type: FUNCTION; Schema: taller; Owner: -
--

CREATE FUNCTION taller.fn_proteger_factura_detalle() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_id_factura INTEGER;
    v_bloqueada BOOLEAN;
BEGIN

    IF TG_OP = 'INSERT' THEN
        v_id_factura := NEW.id_factura;

    ELSIF TG_OP = 'DELETE' THEN
        v_id_factura := OLD.id_factura;

    ELSE
        -- Evitar mover conceptos entre facturas
        IF NEW.id_factura IS DISTINCT FROM OLD.id_factura THEN
            RAISE EXCEPTION
                'No se permite mover conceptos entre documentos.';
        END IF;

        v_id_factura := OLD.id_factura;
    END IF;

    -- Bloquear el encabezado durante la comprobación
    SELECT bloqueada
    INTO v_bloqueada
    FROM taller.facturas
    WHERE id_factura = v_id_factura
    FOR UPDATE;

    IF v_bloqueada = TRUE THEN
        RAISE EXCEPTION
            'Documento protegido: no se permite alterar su detalle.';
    END IF;

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;

    RETURN NEW;
END;
$$;


--
-- Name: fn_proteger_facturas(); Type: FUNCTION; Schema: taller; Owner: -
--

CREATE FUNCTION taller.fn_proteger_facturas() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_cantidad INTEGER;
    v_servicios NUMERIC(12,2);
    v_repuestos NUMERIC(12,2);
BEGIN

    -- No permitir eliminar documentos
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION
            'No se permite eliminar documentos de cobro.';
    END IF;

    -- No modificar documentos bloqueados
    IF OLD.bloqueada = TRUE THEN
        RAISE EXCEPTION
            'Documento emitido: no se permiten modificaciones.';
    END IF;

    -- Solo permitir cerrar el documento nuevo
    IF NEW.bloqueada IS DISTINCT FROM TRUE THEN
        RAISE EXCEPTION
            'Solo se permite bloquear el documento nuevo.';
    END IF;

    -- No permitir cambiar otros datos al bloquearlo
    IF NEW.id_factura IS DISTINCT FROM OLD.id_factura
       OR NEW.id_orden IS DISTINCT FROM OLD.id_orden
       OR NEW.numero_interno IS DISTINCT FROM OLD.numero_interno
       OR NEW.fecha_emision IS DISTINCT FROM OLD.fecha_emision
       OR NEW.subtotal_servicios IS DISTINCT FROM OLD.subtotal_servicios
       OR NEW.subtotal_repuestos IS DISTINCT FROM OLD.subtotal_repuestos
       OR NEW.impuestos IS DISTINCT FROM OLD.impuestos
       OR NEW.estado IS DISTINCT FROM OLD.estado THEN

        RAISE EXCEPTION
            'No se pueden modificar los datos al emitir.';
    END IF;

    -- Comprobar los conceptos del documento
    SELECT
        COUNT(*),
        COALESCE(SUM(
            CASE
                WHEN tipo = 'SERVICIO'
                THEN subtotal
                ELSE 0
            END
        ), 0),
        COALESCE(SUM(
            CASE
                WHEN tipo = 'REPUESTO'
                THEN subtotal
                ELSE 0
            END
        ), 0)
    INTO
        v_cantidad,
        v_servicios,
        v_repuestos
    FROM taller.factura_detalle
    WHERE id_factura = OLD.id_factura;

    -- Validar importes antes de bloquear
    IF v_cantidad = 0
       OR v_servicios <> NEW.subtotal_servicios
       OR v_repuestos <> NEW.subtotal_repuestos THEN

        RAISE EXCEPTION
            'Los totales del documento no coinciden con su detalle.';
    END IF;

    RETURN NEW;
END;
$$;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: bahias; Type: TABLE; Schema: taller; Owner: -
--

CREATE TABLE taller.bahias (
    id_bahia integer NOT NULL,
    numero_bahia integer NOT NULL,
    descripcion character varying(150),
    activa boolean DEFAULT true
);


--
-- Name: bahias_id_bahia_seq; Type: SEQUENCE; Schema: taller; Owner: -
--

ALTER TABLE taller.bahias ALTER COLUMN id_bahia ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME taller.bahias_id_bahia_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: citas; Type: TABLE; Schema: taller; Owner: -
--

CREATE TABLE taller.citas (
    id_cita integer NOT NULL,
    id_vehiculo integer NOT NULL,
    id_mecanico integer NOT NULL,
    id_bahia integer NOT NULL,
    fecha date NOT NULL,
    turno character varying(10) NOT NULL,
    motivo character varying(200),
    estado character varying(20) DEFAULT 'PROGRAMADA'::character varying NOT NULL,
    CONSTRAINT citas_estado_check CHECK (((estado)::text = ANY ((ARRAY['PROGRAMADA'::character varying, 'CONFIRMADA'::character varying, 'EN_PROCESO'::character varying, 'COMPLETADA'::character varying, 'CANCELADA'::character varying])::text[]))),
    CONSTRAINT citas_turno_check CHECK (((turno)::text = ANY ((ARRAY['MANANA'::character varying, 'TARDE'::character varying])::text[])))
);


--
-- Name: citas_id_cita_seq; Type: SEQUENCE; Schema: taller; Owner: -
--

ALTER TABLE taller.citas ALTER COLUMN id_cita ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME taller.citas_id_cita_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: clientes; Type: TABLE; Schema: taller; Owner: -
--

CREATE TABLE taller.clientes (
    id_cliente integer NOT NULL,
    nombre character varying(100) NOT NULL,
    telefono character varying(20) NOT NULL,
    correo character varying(100),
    direccion character varying(200)
);


--
-- Name: clientes_id_cliente_seq; Type: SEQUENCE; Schema: taller; Owner: -
--

ALTER TABLE taller.clientes ALTER COLUMN id_cliente ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME taller.clientes_id_cliente_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: detalle_repuestos; Type: TABLE; Schema: taller; Owner: -
--

CREATE TABLE taller.detalle_repuestos (
    id_detalle_repuesto integer NOT NULL,
    id_orden integer NOT NULL,
    id_repuesto integer NOT NULL,
    cantidad integer NOT NULL,
    precio_aplicado numeric(10,2) NOT NULL,
    CONSTRAINT detalle_repuestos_cantidad_check CHECK ((cantidad > 0)),
    CONSTRAINT detalle_repuestos_precio_aplicado_check CHECK ((precio_aplicado >= (0)::numeric))
);


--
-- Name: detalle_repuestos_id_detalle_repuesto_seq; Type: SEQUENCE; Schema: taller; Owner: -
--

ALTER TABLE taller.detalle_repuestos ALTER COLUMN id_detalle_repuesto ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME taller.detalle_repuestos_id_detalle_repuesto_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: detalle_servicios; Type: TABLE; Schema: taller; Owner: -
--

CREATE TABLE taller.detalle_servicios (
    id_detalle_servicio integer NOT NULL,
    id_orden integer NOT NULL,
    id_servicio integer NOT NULL,
    cantidad integer DEFAULT 1 NOT NULL,
    precio_aplicado numeric(10,2) NOT NULL,
    CONSTRAINT detalle_servicios_cantidad_check CHECK ((cantidad > 0)),
    CONSTRAINT detalle_servicios_precio_aplicado_check CHECK ((precio_aplicado >= (0)::numeric))
);


--
-- Name: detalle_servicios_id_detalle_servicio_seq; Type: SEQUENCE; Schema: taller; Owner: -
--

ALTER TABLE taller.detalle_servicios ALTER COLUMN id_detalle_servicio ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME taller.detalle_servicios_id_detalle_servicio_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: factura_detalle; Type: TABLE; Schema: taller; Owner: -
--

CREATE TABLE taller.factura_detalle (
    id_detalle integer NOT NULL,
    id_factura integer NOT NULL,
    tipo character varying(10) NOT NULL,
    descripcion character varying(160) NOT NULL,
    cantidad integer NOT NULL,
    precio_unitario numeric(12,2) NOT NULL,
    subtotal numeric(12,2) GENERATED ALWAYS AS (((cantidad)::numeric * precio_unitario)) STORED,
    CONSTRAINT factura_detalle_cantidad_check CHECK ((cantidad > 0)),
    CONSTRAINT factura_detalle_precio_unitario_check CHECK ((precio_unitario >= (0)::numeric)),
    CONSTRAINT factura_detalle_tipo_check CHECK (((tipo)::text = ANY ((ARRAY['SERVICIO'::character varying, 'REPUESTO'::character varying])::text[])))
);


--
-- Name: factura_detalle_id_detalle_seq; Type: SEQUENCE; Schema: taller; Owner: -
--

ALTER TABLE taller.factura_detalle ALTER COLUMN id_detalle ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME taller.factura_detalle_id_detalle_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: facturas; Type: TABLE; Schema: taller; Owner: -
--

CREATE TABLE taller.facturas (
    id_factura integer NOT NULL,
    id_orden integer NOT NULL,
    numero_interno character varying(30) NOT NULL,
    fecha_emision timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    subtotal_servicios numeric(12,2) DEFAULT 0 NOT NULL,
    subtotal_repuestos numeric(12,2) DEFAULT 0 NOT NULL,
    impuestos numeric(12,2) DEFAULT 0 NOT NULL,
    total numeric(12,2) GENERATED ALWAYS AS (((subtotal_servicios + subtotal_repuestos) + impuestos)) STORED,
    estado character varying(15) DEFAULT 'EMITIDA'::character varying NOT NULL,
    bloqueada boolean DEFAULT false NOT NULL,
    CONSTRAINT facturas_estado_check CHECK (((estado)::text = ANY ((ARRAY['EMITIDA'::character varying, 'ANULADA'::character varying])::text[]))),
    CONSTRAINT facturas_impuestos_check CHECK ((impuestos >= (0)::numeric)),
    CONSTRAINT facturas_subtotal_repuestos_check CHECK ((subtotal_repuestos >= (0)::numeric)),
    CONSTRAINT facturas_subtotal_servicios_check CHECK ((subtotal_servicios >= (0)::numeric))
);


--
-- Name: facturas_id_factura_seq; Type: SEQUENCE; Schema: taller; Owner: -
--

ALTER TABLE taller.facturas ALTER COLUMN id_factura ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME taller.facturas_id_factura_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: mecanicos; Type: TABLE; Schema: taller; Owner: -
--

CREATE TABLE taller.mecanicos (
    id_mecanico integer NOT NULL,
    nombre character varying(100) NOT NULL,
    especialidad character varying(100),
    telefono character varying(20),
    activo boolean DEFAULT true
);


--
-- Name: mecanicos_id_mecanico_seq; Type: SEQUENCE; Schema: taller; Owner: -
--

ALTER TABLE taller.mecanicos ALTER COLUMN id_mecanico ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME taller.mecanicos_id_mecanico_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: numeracion_documentos; Type: SEQUENCE; Schema: taller; Owner: -
--

CREATE SEQUENCE taller.numeracion_documentos
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: ordenes_trabajo; Type: TABLE; Schema: taller; Owner: -
--

CREATE TABLE taller.ordenes_trabajo (
    id_orden integer NOT NULL,
    id_cita integer NOT NULL,
    fecha_recepcion timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    kilometraje_entrada integer NOT NULL,
    diagnostico text,
    observaciones text,
    estado character varying(20) DEFAULT 'ABIERTA'::character varying NOT NULL,
    fecha_entrega timestamp without time zone,
    CONSTRAINT ordenes_trabajo_estado_check CHECK (((estado)::text = ANY ((ARRAY['ABIERTA'::character varying, 'EN_PROCESO'::character varying, 'FINALIZADA'::character varying, 'ENTREGADA'::character varying, 'CANCELADA'::character varying])::text[]))),
    CONSTRAINT ordenes_trabajo_kilometraje_entrada_check CHECK ((kilometraje_entrada >= 0))
);


--
-- Name: ordenes_trabajo_id_orden_seq; Type: SEQUENCE; Schema: taller; Owner: -
--

ALTER TABLE taller.ordenes_trabajo ALTER COLUMN id_orden ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME taller.ordenes_trabajo_id_orden_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: pagos; Type: TABLE; Schema: taller; Owner: -
--

CREATE TABLE taller.pagos (
    id_pago integer NOT NULL,
    id_orden integer NOT NULL,
    fecha_pago timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    monto numeric(10,2) NOT NULL,
    metodo_pago character varying(20) NOT NULL,
    referencia character varying(100),
    CONSTRAINT pagos_metodo_pago_check CHECK (((metodo_pago)::text = ANY ((ARRAY['EFECTIVO'::character varying, 'TARJETA'::character varying, 'TRANSFERENCIA'::character varying])::text[]))),
    CONSTRAINT pagos_monto_check CHECK ((monto > (0)::numeric))
);


--
-- Name: pagos_id_pago_seq; Type: SEQUENCE; Schema: taller; Owner: -
--

ALTER TABLE taller.pagos ALTER COLUMN id_pago ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME taller.pagos_id_pago_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: repuestos; Type: TABLE; Schema: taller; Owner: -
--

CREATE TABLE taller.repuestos (
    id_repuesto integer NOT NULL,
    codigo character varying(30) NOT NULL,
    nombre character varying(100) NOT NULL,
    descripcion text,
    precio_unitario numeric(10,2) NOT NULL,
    stock integer DEFAULT 0 NOT NULL,
    CONSTRAINT repuestos_precio_unitario_check CHECK ((precio_unitario >= (0)::numeric)),
    CONSTRAINT repuestos_stock_check CHECK ((stock >= 0))
);


--
-- Name: repuestos_id_repuesto_seq; Type: SEQUENCE; Schema: taller; Owner: -
--

ALTER TABLE taller.repuestos ALTER COLUMN id_repuesto ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME taller.repuestos_id_repuesto_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: servicios; Type: TABLE; Schema: taller; Owner: -
--

CREATE TABLE taller.servicios (
    id_servicio integer NOT NULL,
    nombre character varying(100) NOT NULL,
    descripcion text,
    precio_base numeric(10,2) NOT NULL,
    activo boolean DEFAULT true NOT NULL,
    CONSTRAINT servicios_precio_base_check CHECK ((precio_base >= (0)::numeric))
);


--
-- Name: servicios_id_servicio_seq; Type: SEQUENCE; Schema: taller; Owner: -
--

ALTER TABLE taller.servicios ALTER COLUMN id_servicio ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME taller.servicios_id_servicio_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: vehiculos; Type: TABLE; Schema: taller; Owner: -
--

CREATE TABLE taller.vehiculos (
    id_vehiculo integer NOT NULL,
    id_cliente integer NOT NULL,
    placa character varying(20) NOT NULL,
    marca character varying(50) NOT NULL,
    modelo character varying(50) NOT NULL,
    anio integer,
    vin character varying(17)
);


--
-- Name: vehiculos_id_vehiculo_seq; Type: SEQUENCE; Schema: taller; Owner: -
--

ALTER TABLE taller.vehiculos ALTER COLUMN id_vehiculo ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME taller.vehiculos_id_vehiculo_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Data for Name: bahias; Type: TABLE DATA; Schema: taller; Owner: -
--

COPY taller.bahias (id_bahia, numero_bahia, descripcion, activa) FROM stdin;
1	1	Mantenimiento general	t
2	2	Reparaciones mecánicas	t
\.


--
-- Data for Name: citas; Type: TABLE DATA; Schema: taller; Owner: -
--

COPY taller.citas (id_cita, id_vehiculo, id_mecanico, id_bahia, fecha, turno, motivo, estado) FROM stdin;
1	1	1	1	2026-11-27	MANANA	Cambio de aceite	COMPLETADA
4	4	1	1	2026-12-02	MANANA	Mantenimiento preventivo	PROGRAMADA
6	3	2	2	2026-11-28	TARDE	Prueba	COMPLETADA
2	2	2	2	2026-12-01	MANANA	Revisión de frenos	COMPLETADA
3	3	1	1	2026-12-01	TARDE	Diagnóstico general	CANCELADA
7	5	1	1	2026-12-03	MANANA	Cambio de Aceite	PROGRAMADA
8	3	2	2	2026-12-03	TARDE	Alineamiento	COMPLETADA
\.


--
-- Data for Name: clientes; Type: TABLE DATA; Schema: taller; Owner: -
--

COPY taller.clientes (id_cliente, nombre, telefono, correo, direccion) FROM stdin;
1	José Martínez	9999-1111	jose@gmail.com	San Pedro Sula
2	Andrea Flores	9888-2222	andrea@gmail.com	San Pedro Sula
3	Daniel Rivera	9777-3333	daniel@gmail.com	Choloma
4	María Hernández	9999-4444	maria@example.com	San Pedro Sula
5	Robert Taylor	8888-0000	example@gmail.com	San Pedro Sula
\.


--
-- Data for Name: detalle_repuestos; Type: TABLE DATA; Schema: taller; Owner: -
--

COPY taller.detalle_repuestos (id_detalle_repuesto, id_orden, id_repuesto, cantidad, precio_aplicado) FROM stdin;
1	1	1	1	180.00
5	2	2	1	850.00
6	3	1	1	180.00
7	4	3	1	120.00
\.


--
-- Data for Name: detalle_servicios; Type: TABLE DATA; Schema: taller; Owner: -
--

COPY taller.detalle_servicios (id_detalle_servicio, id_orden, id_servicio, cantidad, precio_aplicado) FROM stdin;
1	1	1	1	350.00
2	2	3	1	300.00
3	3	1	1	350.00
4	4	3	1	300.00
\.


--
-- Data for Name: factura_detalle; Type: TABLE DATA; Schema: taller; Owner: -
--

COPY taller.factura_detalle (id_detalle, id_factura, tipo, descripcion, cantidad, precio_unitario) FROM stdin;
1	1	REPUESTO	Filtro de aceite	1	180.00
2	1	SERVICIO	Cambio de aceite	1	350.00
3	2	REPUESTO	Bujía	1	120.00
4	2	SERVICIO	Diagnóstico general	1	300.00
\.


--
-- Data for Name: facturas; Type: TABLE DATA; Schema: taller; Owner: -
--

COPY taller.facturas (id_factura, id_orden, numero_interno, fecha_emision, subtotal_servicios, subtotal_repuestos, impuestos, estado, bloqueada) FROM stdin;
2	4	COBRO-000002	2026-12-03 21:39:10.436564	300.00	120.00	0.00	EMITIDA	t
1	1	COBRO-000001	2026-12-03 20:47:12.646931	350.00	180.00	0.00	EMITIDA	t
\.


--
-- Data for Name: mecanicos; Type: TABLE DATA; Schema: taller; Owner: -
--

COPY taller.mecanicos (id_mecanico, nombre, especialidad, telefono, activo) FROM stdin;
1	Carlos López	Mantenimiento general	9555-1111	t
2	Luis Reyes	Frenos y suspensión	9555-2222	t
\.


--
-- Data for Name: ordenes_trabajo; Type: TABLE DATA; Schema: taller; Owner: -
--

COPY taller.ordenes_trabajo (id_orden, id_cita, fecha_recepcion, kilometraje_entrada, diagnostico, observaciones, estado, fecha_entrega) FROM stdin;
1	1	2026-11-27 08:00:00	85000	Mantenimiento preventivo	Se realizó cambio de aceite y filtro	FINALIZADA	\N
3	2	2026-12-03 19:42:15.074526	95000	Fuga de aceite	Se recomienda cambiar empaques.	ENTREGADA	2026-12-03 20:05:38.192285
2	6	2026-11-28 18:12:00.187945	45500	Desgaste en pastillas de freno delanteras	Se recomienda reemplazar las pastillas de freno	ENTREGADA	2026-12-03 20:13:40.777749
4	8	2026-12-03 21:37:59.882665	200000	Puntas malas	Se recomienda cambiar puntas.	FINALIZADA	\N
\.


--
-- Data for Name: pagos; Type: TABLE DATA; Schema: taller; Owner: -
--

COPY taller.pagos (id_pago, id_orden, fecha_pago, monto, metodo_pago, referencia) FROM stdin;
1	1	2026-11-28 16:58:06.439865	300.00	EFECTIVO	ABONO-001
2	3	2026-12-03 19:48:39.609189	530.00	EFECTIVO	\N
3	2	2026-12-03 20:13:07.722764	1150.00	TARJETA	HN-0000001
\.


--
-- Data for Name: repuestos; Type: TABLE DATA; Schema: taller; Owner: -
--

COPY taller.repuestos (id_repuesto, codigo, nombre, descripcion, precio_unitario, stock) FROM stdin;
2	REP002	Pastillas de freno	\N	850.00	14
1	REP001	Filtro de aceite	\N	180.00	18
3	REP003	Bujía	\N	120.00	39
\.


--
-- Data for Name: servicios; Type: TABLE DATA; Schema: taller; Owner: -
--

COPY taller.servicios (id_servicio, nombre, descripcion, precio_base, activo) FROM stdin;
1	Cambio de aceite	Servicio de lubricación	350.00	t
2	Revisión de frenos	Inspección del sistema de frenos	500.00	t
3	Diagnóstico general	Revisión general del vehículo	300.00	t
\.


--
-- Data for Name: vehiculos; Type: TABLE DATA; Schema: taller; Owner: -
--

COPY taller.vehiculos (id_vehiculo, id_cliente, placa, marca, modelo, anio, vin) FROM stdin;
1	1	HAA-1234	Toyota	Corolla	2018	\N
2	2	HBB-5678	Honda	Civic	2020	\N
3	3	HCC-9012	Hyundai	Elantra	2017	\N
4	4	HDD-4567	Toyota	Hilux	2021	\N
5	5	HDD-0707	Toyota	Corolla	2015	\N
\.


--
-- Name: bahias_id_bahia_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.bahias_id_bahia_seq', 2, true);


--
-- Name: citas_id_cita_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.citas_id_cita_seq', 8, true);


--
-- Name: clientes_id_cliente_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.clientes_id_cliente_seq', 5, true);


--
-- Name: detalle_repuestos_id_detalle_repuesto_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.detalle_repuestos_id_detalle_repuesto_seq', 7, true);


--
-- Name: detalle_servicios_id_detalle_servicio_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.detalle_servicios_id_detalle_servicio_seq', 4, true);


--
-- Name: factura_detalle_id_detalle_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.factura_detalle_id_detalle_seq', 4, true);


--
-- Name: facturas_id_factura_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.facturas_id_factura_seq', 2, true);


--
-- Name: mecanicos_id_mecanico_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.mecanicos_id_mecanico_seq', 2, true);


--
-- Name: numeracion_documentos; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.numeracion_documentos', 2, true);


--
-- Name: ordenes_trabajo_id_orden_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.ordenes_trabajo_id_orden_seq', 4, true);


--
-- Name: pagos_id_pago_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.pagos_id_pago_seq', 3, true);


--
-- Name: repuestos_id_repuesto_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.repuestos_id_repuesto_seq', 3, true);


--
-- Name: servicios_id_servicio_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.servicios_id_servicio_seq', 3, true);


--
-- Name: vehiculos_id_vehiculo_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.vehiculos_id_vehiculo_seq', 5, true);


--
-- Name: bahias bahias_numero_bahia_key; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.bahias
    ADD CONSTRAINT bahias_numero_bahia_key UNIQUE (numero_bahia);


--
-- Name: bahias bahias_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.bahias
    ADD CONSTRAINT bahias_pkey PRIMARY KEY (id_bahia);


--
-- Name: citas citas_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.citas
    ADD CONSTRAINT citas_pkey PRIMARY KEY (id_cita);


--
-- Name: clientes clientes_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.clientes
    ADD CONSTRAINT clientes_pkey PRIMARY KEY (id_cliente);


--
-- Name: detalle_repuestos detalle_repuestos_id_orden_id_repuesto_key; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.detalle_repuestos
    ADD CONSTRAINT detalle_repuestos_id_orden_id_repuesto_key UNIQUE (id_orden, id_repuesto);


--
-- Name: detalle_repuestos detalle_repuestos_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.detalle_repuestos
    ADD CONSTRAINT detalle_repuestos_pkey PRIMARY KEY (id_detalle_repuesto);


--
-- Name: detalle_servicios detalle_servicios_id_orden_id_servicio_key; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.detalle_servicios
    ADD CONSTRAINT detalle_servicios_id_orden_id_servicio_key UNIQUE (id_orden, id_servicio);


--
-- Name: detalle_servicios detalle_servicios_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.detalle_servicios
    ADD CONSTRAINT detalle_servicios_pkey PRIMARY KEY (id_detalle_servicio);


--
-- Name: factura_detalle factura_detalle_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.factura_detalle
    ADD CONSTRAINT factura_detalle_pkey PRIMARY KEY (id_detalle);


--
-- Name: facturas facturas_id_orden_key; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.facturas
    ADD CONSTRAINT facturas_id_orden_key UNIQUE (id_orden);


--
-- Name: facturas facturas_numero_interno_key; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.facturas
    ADD CONSTRAINT facturas_numero_interno_key UNIQUE (numero_interno);


--
-- Name: facturas facturas_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.facturas
    ADD CONSTRAINT facturas_pkey PRIMARY KEY (id_factura);


--
-- Name: mecanicos mecanicos_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.mecanicos
    ADD CONSTRAINT mecanicos_pkey PRIMARY KEY (id_mecanico);


--
-- Name: ordenes_trabajo ordenes_trabajo_id_cita_key; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.ordenes_trabajo
    ADD CONSTRAINT ordenes_trabajo_id_cita_key UNIQUE (id_cita);


--
-- Name: ordenes_trabajo ordenes_trabajo_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.ordenes_trabajo
    ADD CONSTRAINT ordenes_trabajo_pkey PRIMARY KEY (id_orden);


--
-- Name: pagos pagos_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.pagos
    ADD CONSTRAINT pagos_pkey PRIMARY KEY (id_pago);


--
-- Name: repuestos repuestos_codigo_key; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.repuestos
    ADD CONSTRAINT repuestos_codigo_key UNIQUE (codigo);


--
-- Name: repuestos repuestos_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.repuestos
    ADD CONSTRAINT repuestos_pkey PRIMARY KEY (id_repuesto);


--
-- Name: servicios servicios_nombre_key; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.servicios
    ADD CONSTRAINT servicios_nombre_key UNIQUE (nombre);


--
-- Name: servicios servicios_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.servicios
    ADD CONSTRAINT servicios_pkey PRIMARY KEY (id_servicio);


--
-- Name: vehiculos vehiculos_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.vehiculos
    ADD CONSTRAINT vehiculos_pkey PRIMARY KEY (id_vehiculo);


--
-- Name: vehiculos vehiculos_placa_key; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.vehiculos
    ADD CONSTRAINT vehiculos_placa_key UNIQUE (placa);


--
-- Name: vehiculos vehiculos_vin_key; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.vehiculos
    ADD CONSTRAINT vehiculos_vin_key UNIQUE (vin);


--
-- Name: uq_cita_bahia_turno; Type: INDEX; Schema: taller; Owner: -
--

CREATE UNIQUE INDEX uq_cita_bahia_turno ON taller.citas USING btree (id_bahia, fecha, turno) WHERE ((estado)::text <> 'CANCELADA'::text);


--
-- Name: uq_cita_mecanico_turno; Type: INDEX; Schema: taller; Owner: -
--

CREATE UNIQUE INDEX uq_cita_mecanico_turno ON taller.citas USING btree (id_mecanico, fecha, turno) WHERE ((estado)::text <> 'CANCELADA'::text);


--
-- Name: detalle_repuestos trg_actualizar_stock; Type: TRIGGER; Schema: taller; Owner: -
--

CREATE TRIGGER trg_actualizar_stock AFTER INSERT OR DELETE OR UPDATE ON taller.detalle_repuestos FOR EACH ROW EXECUTE FUNCTION taller.fn_actualizar_stock();


--
-- Name: detalle_repuestos trg_proteger_detalle_repuestos; Type: TRIGGER; Schema: taller; Owner: -
--

CREATE TRIGGER trg_proteger_detalle_repuestos BEFORE INSERT OR DELETE OR UPDATE ON taller.detalle_repuestos FOR EACH ROW EXECUTE FUNCTION taller.fn_proteger_detalles_orden();


--
-- Name: detalle_servicios trg_proteger_detalle_servicios; Type: TRIGGER; Schema: taller; Owner: -
--

CREATE TRIGGER trg_proteger_detalle_servicios BEFORE INSERT OR DELETE OR UPDATE ON taller.detalle_servicios FOR EACH ROW EXECUTE FUNCTION taller.fn_proteger_detalles_orden();


--
-- Name: factura_detalle trg_proteger_factura_detalle; Type: TRIGGER; Schema: taller; Owner: -
--

CREATE TRIGGER trg_proteger_factura_detalle BEFORE INSERT OR DELETE OR UPDATE ON taller.factura_detalle FOR EACH ROW EXECUTE FUNCTION taller.fn_proteger_factura_detalle();


--
-- Name: facturas trg_proteger_facturas; Type: TRIGGER; Schema: taller; Owner: -
--

CREATE TRIGGER trg_proteger_facturas BEFORE DELETE OR UPDATE ON taller.facturas FOR EACH ROW EXECUTE FUNCTION taller.fn_proteger_facturas();


--
-- Name: citas citas_id_bahia_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.citas
    ADD CONSTRAINT citas_id_bahia_fkey FOREIGN KEY (id_bahia) REFERENCES taller.bahias(id_bahia);


--
-- Name: citas citas_id_mecanico_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.citas
    ADD CONSTRAINT citas_id_mecanico_fkey FOREIGN KEY (id_mecanico) REFERENCES taller.mecanicos(id_mecanico);


--
-- Name: citas citas_id_vehiculo_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.citas
    ADD CONSTRAINT citas_id_vehiculo_fkey FOREIGN KEY (id_vehiculo) REFERENCES taller.vehiculos(id_vehiculo);


--
-- Name: detalle_repuestos detalle_repuestos_id_orden_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.detalle_repuestos
    ADD CONSTRAINT detalle_repuestos_id_orden_fkey FOREIGN KEY (id_orden) REFERENCES taller.ordenes_trabajo(id_orden);


--
-- Name: detalle_repuestos detalle_repuestos_id_repuesto_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.detalle_repuestos
    ADD CONSTRAINT detalle_repuestos_id_repuesto_fkey FOREIGN KEY (id_repuesto) REFERENCES taller.repuestos(id_repuesto);


--
-- Name: detalle_servicios detalle_servicios_id_orden_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.detalle_servicios
    ADD CONSTRAINT detalle_servicios_id_orden_fkey FOREIGN KEY (id_orden) REFERENCES taller.ordenes_trabajo(id_orden);


--
-- Name: detalle_servicios detalle_servicios_id_servicio_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.detalle_servicios
    ADD CONSTRAINT detalle_servicios_id_servicio_fkey FOREIGN KEY (id_servicio) REFERENCES taller.servicios(id_servicio);


--
-- Name: factura_detalle factura_detalle_id_factura_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.factura_detalle
    ADD CONSTRAINT factura_detalle_id_factura_fkey FOREIGN KEY (id_factura) REFERENCES taller.facturas(id_factura);


--
-- Name: facturas facturas_id_orden_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.facturas
    ADD CONSTRAINT facturas_id_orden_fkey FOREIGN KEY (id_orden) REFERENCES taller.ordenes_trabajo(id_orden);


--
-- Name: ordenes_trabajo ordenes_trabajo_id_cita_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.ordenes_trabajo
    ADD CONSTRAINT ordenes_trabajo_id_cita_fkey FOREIGN KEY (id_cita) REFERENCES taller.citas(id_cita);


--
-- Name: pagos pagos_id_orden_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.pagos
    ADD CONSTRAINT pagos_id_orden_fkey FOREIGN KEY (id_orden) REFERENCES taller.ordenes_trabajo(id_orden);


--
-- Name: vehiculos vehiculos_id_cliente_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.vehiculos
    ADD CONSTRAINT vehiculos_id_cliente_fkey FOREIGN KEY (id_cliente) REFERENCES taller.clientes(id_cliente);


--
-- PostgreSQL database dump complete
--

\unrestrict eVsTrGnuojS0Ajb14LPqzapsrt2J8d5fU4OVHb0pIpPfAlWN4l610zPfu2uQFl5
