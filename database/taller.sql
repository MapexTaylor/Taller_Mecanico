--
-- PostgreSQL database dump
--

\restrict W72DpZXnFcpiOyiFsVXh6JERZonFzgxHljJOr6qQzcngW5npe0zm0AGGr2eloB4

-- Dumped from database version 18.6
-- Dumped by pg_dump version 18.6

-- Started on 2026-11-28 18:44:11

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
-- TOC entry 6 (class 2615 OID 16745)
-- Name: taller; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA taller;


--
-- TOC entry 242 (class 1255 OID 17089)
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


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- TOC entry 227 (class 1259 OID 16785)
-- Name: bahias; Type: TABLE; Schema: taller; Owner: -
--

CREATE TABLE taller.bahias (
    id_bahia integer NOT NULL,
    numero_bahia integer NOT NULL,
    descripcion character varying(150),
    activa boolean DEFAULT true
);


--
-- TOC entry 226 (class 1259 OID 16784)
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
-- TOC entry 229 (class 1259 OID 16796)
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
-- TOC entry 228 (class 1259 OID 16795)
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
-- TOC entry 221 (class 1259 OID 16747)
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
-- TOC entry 220 (class 1259 OID 16746)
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
-- TOC entry 239 (class 1259 OID 16913)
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
-- TOC entry 238 (class 1259 OID 16912)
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
-- TOC entry 235 (class 1259 OID 16869)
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
-- TOC entry 234 (class 1259 OID 16868)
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
-- TOC entry 225 (class 1259 OID 16776)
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
-- TOC entry 224 (class 1259 OID 16775)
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
-- TOC entry 231 (class 1259 OID 16829)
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
    CONSTRAINT ordenes_trabajo_estado_check CHECK (((estado)::text = ANY ((ARRAY['ABIERTA'::character varying, 'EN_PROCESO'::character varying, 'FINALIZADA'::character varying, 'ENTREGADA'::character varying, 'CANCELADA'::character varying])::text[]))),
    CONSTRAINT ordenes_trabajo_kilometraje_entrada_check CHECK ((kilometraje_entrada >= 0))
);


--
-- TOC entry 230 (class 1259 OID 16828)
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
-- TOC entry 241 (class 1259 OID 16938)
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
-- TOC entry 240 (class 1259 OID 16937)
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
-- TOC entry 237 (class 1259 OID 16895)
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
-- TOC entry 236 (class 1259 OID 16894)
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
-- TOC entry 233 (class 1259 OID 16853)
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
-- TOC entry 232 (class 1259 OID 16852)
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
-- TOC entry 223 (class 1259 OID 16756)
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
-- TOC entry 222 (class 1259 OID 16755)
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
-- TOC entry 5135 (class 0 OID 16785)
-- Dependencies: 227
-- Data for Name: bahias; Type: TABLE DATA; Schema: taller; Owner: -
--

INSERT INTO taller.bahias OVERRIDING SYSTEM VALUE VALUES (1, 1, 'Mantenimiento general', true);
INSERT INTO taller.bahias OVERRIDING SYSTEM VALUE VALUES (2, 2, 'Reparaciones mecánicas', true);


--
-- TOC entry 5137 (class 0 OID 16796)
-- Dependencies: 229
-- Data for Name: citas; Type: TABLE DATA; Schema: taller; Owner: -
--

INSERT INTO taller.citas OVERRIDING SYSTEM VALUE VALUES (1, 1, 1, 1, '2026-11-27', 'MANANA', 'Cambio de aceite', 'COMPLETADA');
INSERT INTO taller.citas OVERRIDING SYSTEM VALUE VALUES (2, 2, 2, 2, '2026-12-01', 'MANANA', 'Revisión de frenos', 'PROGRAMADA');
INSERT INTO taller.citas OVERRIDING SYSTEM VALUE VALUES (3, 3, 1, 1, '2026-12-01', 'TARDE', 'Diagnóstico general', 'PROGRAMADA');
INSERT INTO taller.citas OVERRIDING SYSTEM VALUE VALUES (4, 4, 1, 1, '2026-12-02', 'MANANA', 'Mantenimiento preventivo', 'PROGRAMADA');
INSERT INTO taller.citas OVERRIDING SYSTEM VALUE VALUES (6, 3, 2, 2, '2026-11-28', 'TARDE', 'Prueba', 'EN_PROCESO');


--
-- TOC entry 5129 (class 0 OID 16747)
-- Dependencies: 221
-- Data for Name: clientes; Type: TABLE DATA; Schema: taller; Owner: -
--

INSERT INTO taller.clientes OVERRIDING SYSTEM VALUE VALUES (1, 'José Martínez', '9999-1111', 'jose@gmail.com', 'San Pedro Sula');
INSERT INTO taller.clientes OVERRIDING SYSTEM VALUE VALUES (2, 'Andrea Flores', '9888-2222', 'andrea@gmail.com', 'San Pedro Sula');
INSERT INTO taller.clientes OVERRIDING SYSTEM VALUE VALUES (3, 'Daniel Rivera', '9777-3333', 'daniel@gmail.com', 'Choloma');
INSERT INTO taller.clientes OVERRIDING SYSTEM VALUE VALUES (4, 'María Hernández', '9999-4444', 'maria@example.com', 'San Pedro Sula');


--
-- TOC entry 5147 (class 0 OID 16913)
-- Dependencies: 239
-- Data for Name: detalle_repuestos; Type: TABLE DATA; Schema: taller; Owner: -
--

INSERT INTO taller.detalle_repuestos OVERRIDING SYSTEM VALUE VALUES (1, 1, 1, 1, 180.00);


--
-- TOC entry 5143 (class 0 OID 16869)
-- Dependencies: 235
-- Data for Name: detalle_servicios; Type: TABLE DATA; Schema: taller; Owner: -
--

INSERT INTO taller.detalle_servicios OVERRIDING SYSTEM VALUE VALUES (1, 1, 1, 1, 350.00);


--
-- TOC entry 5133 (class 0 OID 16776)
-- Dependencies: 225
-- Data for Name: mecanicos; Type: TABLE DATA; Schema: taller; Owner: -
--

INSERT INTO taller.mecanicos OVERRIDING SYSTEM VALUE VALUES (1, 'Carlos López', 'Mantenimiento general', '9555-1111', true);
INSERT INTO taller.mecanicos OVERRIDING SYSTEM VALUE VALUES (2, 'Luis Reyes', 'Frenos y suspensión', '9555-2222', true);


--
-- TOC entry 5139 (class 0 OID 16829)
-- Dependencies: 231
-- Data for Name: ordenes_trabajo; Type: TABLE DATA; Schema: taller; Owner: -
--

INSERT INTO taller.ordenes_trabajo OVERRIDING SYSTEM VALUE VALUES (1, 1, '2026-11-27 08:00:00', 85000, 'Mantenimiento preventivo', 'Se realizó cambio de aceite y filtro', 'FINALIZADA');
INSERT INTO taller.ordenes_trabajo OVERRIDING SYSTEM VALUE VALUES (2, 6, '2026-11-28 18:12:00.187945', 45500, 'Desgaste en pastillas de freno delanteras', 'Se recomienda reemplazar las pastillas de freno', 'ABIERTA');


--
-- TOC entry 5149 (class 0 OID 16938)
-- Dependencies: 241
-- Data for Name: pagos; Type: TABLE DATA; Schema: taller; Owner: -
--

INSERT INTO taller.pagos OVERRIDING SYSTEM VALUE VALUES (1, 1, '2026-11-28 16:58:06.439865', 300.00, 'EFECTIVO', 'ABONO-001');


--
-- TOC entry 5145 (class 0 OID 16895)
-- Dependencies: 237
-- Data for Name: repuestos; Type: TABLE DATA; Schema: taller; Owner: -
--

INSERT INTO taller.repuestos OVERRIDING SYSTEM VALUE VALUES (2, 'REP002', 'Pastillas de freno', NULL, 850.00, 15);
INSERT INTO taller.repuestos OVERRIDING SYSTEM VALUE VALUES (3, 'REP003', 'Bujía', NULL, 120.00, 40);
INSERT INTO taller.repuestos OVERRIDING SYSTEM VALUE VALUES (1, 'REP001', 'Filtro de aceite', NULL, 180.00, 19);


--
-- TOC entry 5141 (class 0 OID 16853)
-- Dependencies: 233
-- Data for Name: servicios; Type: TABLE DATA; Schema: taller; Owner: -
--

INSERT INTO taller.servicios OVERRIDING SYSTEM VALUE VALUES (1, 'Cambio de aceite', 'Servicio de lubricación', 350.00, true);
INSERT INTO taller.servicios OVERRIDING SYSTEM VALUE VALUES (2, 'Revisión de frenos', 'Inspección del sistema de frenos', 500.00, true);
INSERT INTO taller.servicios OVERRIDING SYSTEM VALUE VALUES (3, 'Diagnóstico general', 'Revisión general del vehículo', 300.00, true);


--
-- TOC entry 5131 (class 0 OID 16756)
-- Dependencies: 223
-- Data for Name: vehiculos; Type: TABLE DATA; Schema: taller; Owner: -
--

INSERT INTO taller.vehiculos OVERRIDING SYSTEM VALUE VALUES (1, 1, 'HAA-1234', 'Toyota', 'Corolla', 2018, NULL);
INSERT INTO taller.vehiculos OVERRIDING SYSTEM VALUE VALUES (2, 2, 'HBB-5678', 'Honda', 'Civic', 2020, NULL);
INSERT INTO taller.vehiculos OVERRIDING SYSTEM VALUE VALUES (3, 3, 'HCC-9012', 'Hyundai', 'Elantra', 2017, NULL);
INSERT INTO taller.vehiculos OVERRIDING SYSTEM VALUE VALUES (4, 4, 'HDD-4567', 'Toyota', 'Hilux', 2021, NULL);


--
-- TOC entry 5155 (class 0 OID 0)
-- Dependencies: 226
-- Name: bahias_id_bahia_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.bahias_id_bahia_seq', 2, true);


--
-- TOC entry 5156 (class 0 OID 0)
-- Dependencies: 228
-- Name: citas_id_cita_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.citas_id_cita_seq', 6, true);


--
-- TOC entry 5157 (class 0 OID 0)
-- Dependencies: 220
-- Name: clientes_id_cliente_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.clientes_id_cliente_seq', 4, true);


--
-- TOC entry 5158 (class 0 OID 0)
-- Dependencies: 238
-- Name: detalle_repuestos_id_detalle_repuesto_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.detalle_repuestos_id_detalle_repuesto_seq', 4, true);


--
-- TOC entry 5159 (class 0 OID 0)
-- Dependencies: 234
-- Name: detalle_servicios_id_detalle_servicio_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.detalle_servicios_id_detalle_servicio_seq', 1, true);


--
-- TOC entry 5160 (class 0 OID 0)
-- Dependencies: 224
-- Name: mecanicos_id_mecanico_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.mecanicos_id_mecanico_seq', 2, true);


--
-- TOC entry 5161 (class 0 OID 0)
-- Dependencies: 230
-- Name: ordenes_trabajo_id_orden_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.ordenes_trabajo_id_orden_seq', 2, true);


--
-- TOC entry 5162 (class 0 OID 0)
-- Dependencies: 240
-- Name: pagos_id_pago_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.pagos_id_pago_seq', 1, true);


--
-- TOC entry 5163 (class 0 OID 0)
-- Dependencies: 236
-- Name: repuestos_id_repuesto_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.repuestos_id_repuesto_seq', 3, true);


--
-- TOC entry 5164 (class 0 OID 0)
-- Dependencies: 232
-- Name: servicios_id_servicio_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.servicios_id_servicio_seq', 3, true);


--
-- TOC entry 5165 (class 0 OID 0)
-- Dependencies: 222
-- Name: vehiculos_id_vehiculo_seq; Type: SEQUENCE SET; Schema: taller; Owner: -
--

SELECT pg_catalog.setval('taller.vehiculos_id_vehiculo_seq', 4, true);


--
-- TOC entry 4941 (class 2606 OID 16794)
-- Name: bahias bahias_numero_bahia_key; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.bahias
    ADD CONSTRAINT bahias_numero_bahia_key UNIQUE (numero_bahia);


--
-- TOC entry 4943 (class 2606 OID 16792)
-- Name: bahias bahias_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.bahias
    ADD CONSTRAINT bahias_pkey PRIMARY KEY (id_bahia);


--
-- TOC entry 4945 (class 2606 OID 16810)
-- Name: citas citas_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.citas
    ADD CONSTRAINT citas_pkey PRIMARY KEY (id_cita);


--
-- TOC entry 4931 (class 2606 OID 16754)
-- Name: clientes clientes_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.clientes
    ADD CONSTRAINT clientes_pkey PRIMARY KEY (id_cliente);


--
-- TOC entry 4965 (class 2606 OID 16926)
-- Name: detalle_repuestos detalle_repuestos_id_orden_id_repuesto_key; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.detalle_repuestos
    ADD CONSTRAINT detalle_repuestos_id_orden_id_repuesto_key UNIQUE (id_orden, id_repuesto);


--
-- TOC entry 4967 (class 2606 OID 16924)
-- Name: detalle_repuestos detalle_repuestos_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.detalle_repuestos
    ADD CONSTRAINT detalle_repuestos_pkey PRIMARY KEY (id_detalle_repuesto);


--
-- TOC entry 4957 (class 2606 OID 16883)
-- Name: detalle_servicios detalle_servicios_id_orden_id_servicio_key; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.detalle_servicios
    ADD CONSTRAINT detalle_servicios_id_orden_id_servicio_key UNIQUE (id_orden, id_servicio);


--
-- TOC entry 4959 (class 2606 OID 16881)
-- Name: detalle_servicios detalle_servicios_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.detalle_servicios
    ADD CONSTRAINT detalle_servicios_pkey PRIMARY KEY (id_detalle_servicio);


--
-- TOC entry 4939 (class 2606 OID 16783)
-- Name: mecanicos mecanicos_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.mecanicos
    ADD CONSTRAINT mecanicos_pkey PRIMARY KEY (id_mecanico);


--
-- TOC entry 4949 (class 2606 OID 16846)
-- Name: ordenes_trabajo ordenes_trabajo_id_cita_key; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.ordenes_trabajo
    ADD CONSTRAINT ordenes_trabajo_id_cita_key UNIQUE (id_cita);


--
-- TOC entry 4951 (class 2606 OID 16844)
-- Name: ordenes_trabajo ordenes_trabajo_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.ordenes_trabajo
    ADD CONSTRAINT ordenes_trabajo_pkey PRIMARY KEY (id_orden);


--
-- TOC entry 4969 (class 2606 OID 16950)
-- Name: pagos pagos_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.pagos
    ADD CONSTRAINT pagos_pkey PRIMARY KEY (id_pago);


--
-- TOC entry 4961 (class 2606 OID 16911)
-- Name: repuestos repuestos_codigo_key; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.repuestos
    ADD CONSTRAINT repuestos_codigo_key UNIQUE (codigo);


--
-- TOC entry 4963 (class 2606 OID 16909)
-- Name: repuestos repuestos_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.repuestos
    ADD CONSTRAINT repuestos_pkey PRIMARY KEY (id_repuesto);


--
-- TOC entry 4953 (class 2606 OID 16867)
-- Name: servicios servicios_nombre_key; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.servicios
    ADD CONSTRAINT servicios_nombre_key UNIQUE (nombre);


--
-- TOC entry 4955 (class 2606 OID 16865)
-- Name: servicios servicios_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.servicios
    ADD CONSTRAINT servicios_pkey PRIMARY KEY (id_servicio);


--
-- TOC entry 4933 (class 2606 OID 16765)
-- Name: vehiculos vehiculos_pkey; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.vehiculos
    ADD CONSTRAINT vehiculos_pkey PRIMARY KEY (id_vehiculo);


--
-- TOC entry 4935 (class 2606 OID 16767)
-- Name: vehiculos vehiculos_placa_key; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.vehiculos
    ADD CONSTRAINT vehiculos_placa_key UNIQUE (placa);


--
-- TOC entry 4937 (class 2606 OID 16769)
-- Name: vehiculos vehiculos_vin_key; Type: CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.vehiculos
    ADD CONSTRAINT vehiculos_vin_key UNIQUE (vin);


--
-- TOC entry 4946 (class 1259 OID 16827)
-- Name: uq_cita_bahia_turno; Type: INDEX; Schema: taller; Owner: -
--

CREATE UNIQUE INDEX uq_cita_bahia_turno ON taller.citas USING btree (id_bahia, fecha, turno) WHERE ((estado)::text <> 'CANCELADA'::text);


--
-- TOC entry 4947 (class 1259 OID 16826)
-- Name: uq_cita_mecanico_turno; Type: INDEX; Schema: taller; Owner: -
--

CREATE UNIQUE INDEX uq_cita_mecanico_turno ON taller.citas USING btree (id_mecanico, fecha, turno) WHERE ((estado)::text <> 'CANCELADA'::text);


--
-- TOC entry 4980 (class 2620 OID 17090)
-- Name: detalle_repuestos trg_actualizar_stock; Type: TRIGGER; Schema: taller; Owner: -
--

CREATE TRIGGER trg_actualizar_stock AFTER INSERT OR DELETE OR UPDATE ON taller.detalle_repuestos FOR EACH ROW EXECUTE FUNCTION taller.fn_actualizar_stock();


--
-- TOC entry 4971 (class 2606 OID 16821)
-- Name: citas citas_id_bahia_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.citas
    ADD CONSTRAINT citas_id_bahia_fkey FOREIGN KEY (id_bahia) REFERENCES taller.bahias(id_bahia);


--
-- TOC entry 4972 (class 2606 OID 16816)
-- Name: citas citas_id_mecanico_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.citas
    ADD CONSTRAINT citas_id_mecanico_fkey FOREIGN KEY (id_mecanico) REFERENCES taller.mecanicos(id_mecanico);


--
-- TOC entry 4973 (class 2606 OID 16811)
-- Name: citas citas_id_vehiculo_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.citas
    ADD CONSTRAINT citas_id_vehiculo_fkey FOREIGN KEY (id_vehiculo) REFERENCES taller.vehiculos(id_vehiculo);


--
-- TOC entry 4977 (class 2606 OID 16927)
-- Name: detalle_repuestos detalle_repuestos_id_orden_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.detalle_repuestos
    ADD CONSTRAINT detalle_repuestos_id_orden_fkey FOREIGN KEY (id_orden) REFERENCES taller.ordenes_trabajo(id_orden);


--
-- TOC entry 4978 (class 2606 OID 16932)
-- Name: detalle_repuestos detalle_repuestos_id_repuesto_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.detalle_repuestos
    ADD CONSTRAINT detalle_repuestos_id_repuesto_fkey FOREIGN KEY (id_repuesto) REFERENCES taller.repuestos(id_repuesto);


--
-- TOC entry 4975 (class 2606 OID 16884)
-- Name: detalle_servicios detalle_servicios_id_orden_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.detalle_servicios
    ADD CONSTRAINT detalle_servicios_id_orden_fkey FOREIGN KEY (id_orden) REFERENCES taller.ordenes_trabajo(id_orden);


--
-- TOC entry 4976 (class 2606 OID 16889)
-- Name: detalle_servicios detalle_servicios_id_servicio_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.detalle_servicios
    ADD CONSTRAINT detalle_servicios_id_servicio_fkey FOREIGN KEY (id_servicio) REFERENCES taller.servicios(id_servicio);


--
-- TOC entry 4974 (class 2606 OID 16847)
-- Name: ordenes_trabajo ordenes_trabajo_id_cita_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.ordenes_trabajo
    ADD CONSTRAINT ordenes_trabajo_id_cita_fkey FOREIGN KEY (id_cita) REFERENCES taller.citas(id_cita);


--
-- TOC entry 4979 (class 2606 OID 16951)
-- Name: pagos pagos_id_orden_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.pagos
    ADD CONSTRAINT pagos_id_orden_fkey FOREIGN KEY (id_orden) REFERENCES taller.ordenes_trabajo(id_orden);


--
-- TOC entry 4970 (class 2606 OID 16770)
-- Name: vehiculos vehiculos_id_cliente_fkey; Type: FK CONSTRAINT; Schema: taller; Owner: -
--

ALTER TABLE ONLY taller.vehiculos
    ADD CONSTRAINT vehiculos_id_cliente_fkey FOREIGN KEY (id_cliente) REFERENCES taller.clientes(id_cliente);


-- Completed on 2026-11-28 18:44:11

--
-- PostgreSQL database dump complete
--

\unrestrict W72DpZXnFcpiOyiFsVXh6JERZonFzgxHljJOr6qQzcngW5npe0zm0AGGr2eloB4

