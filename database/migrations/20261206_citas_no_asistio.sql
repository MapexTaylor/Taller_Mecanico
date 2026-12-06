-- Taller Mecanico - Migracion de estado NO_ASISTIO
-- Ejecutar en taller_mecanico (PostgreSQL), preferiblemente con Flask detenido.
-- Conserva las citas existentes y no marca ausencias automaticamente.
-- Si aparece un error, toda la transaccion se revierte.

BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';

DO $$
DECLARE
    v_tipo text;
    v_checks integer;
    v_check record;
BEGIN
    SELECT data_type INTO v_tipo
    FROM information_schema.columns
    WHERE table_schema = 'taller'
      AND table_name = 'citas'
      AND column_name = 'estado';

    IF v_tipo IS NULL THEN
        RAISE EXCEPTION 'No existe taller.citas.estado';
    ELSIF v_tipo NOT IN ('character varying', 'character', 'text') THEN
        RAISE EXCEPTION 'El tipo de taller.citas.estado es %, hay que revisar la migracion', v_tipo;
    END IF;

    SELECT count(*) INTO v_checks
    FROM pg_constraint c
    WHERE c.conrelid = 'taller.citas'::regclass
      AND c.contype = 'c'
      AND pg_get_constraintdef(c.oid) ILIKE '%estado%';

    IF v_checks > 1 THEN
        RAISE EXCEPTION 'Hay % restricciones CHECK sobre estado; revisar antes de modificarlas', v_checks;
    END IF;

    FOR v_check IN
        SELECT c.conname,
               pg_get_expr(c.conbin, c.conrelid) AS expresion
        FROM pg_constraint c
        WHERE c.conrelid = 'taller.citas'::regclass
          AND c.contype = 'c'
          AND pg_get_constraintdef(c.oid) ILIKE '%estado%'
    LOOP
        IF v_check.expresion NOT ILIKE '%PROGRAMADA%'
           OR v_check.expresion NOT ILIKE '%CONFIRMADA%'
           OR v_check.expresion NOT ILIKE '%EN_PROCESO%'
           OR v_check.expresion NOT ILIKE '%COMPLETADA%'
           OR v_check.expresion NOT ILIKE '%CANCELADA%' THEN
            RAISE EXCEPTION 'Restriccion % desconocida: %; revisar manualmente',
                v_check.conname, v_check.expresion;
        END IF;

        IF v_check.expresion NOT ILIKE '%NO_ASISTIO%' THEN
            EXECUTE format('ALTER TABLE taller.citas DROP CONSTRAINT %I',
                           v_check.conname);
            EXECUTE format(
                'ALTER TABLE taller.citas ADD CONSTRAINT %I CHECK ((%s) OR (estado = %L))',
                v_check.conname,
                v_check.expresion,
                'NO_ASISTIO'
            );
        END IF;
    END LOOP;

    IF v_checks = 0 THEN
        ALTER TABLE taller.citas
        ADD CONSTRAINT ck_citas_estado
        CHECK (estado IN (
            'PROGRAMADA', 'CONFIRMADA', 'EN_PROCESO',
            'COMPLETADA', 'CANCELADA', 'NO_ASISTIO'
        ));
    END IF;
END $$;

-- Las citas canceladas, completadas o con ausencia ya no bloquean
-- nuevas reservas del mismo turno. Se mantienen las validaciones
-- de unicidad para las citas en curso y pendientes.
DROP INDEX IF EXISTS taller.uq_cita_mecanico_turno;
DROP INDEX IF EXISTS taller.uq_cita_bahia_turno;

CREATE UNIQUE INDEX uq_cita_mecanico_turno
ON taller.citas (id_mecanico, fecha, turno)
WHERE estado IN ('PROGRAMADA', 'CONFIRMADA', 'EN_PROCESO');

CREATE UNIQUE INDEX uq_cita_bahia_turno
ON taller.citas (id_bahia, fecha, turno)
WHERE estado IN ('PROGRAMADA', 'CONFIRMADA', 'EN_PROCESO');

-- Este indice ya fue incluido por el compañero, se comprueba su existencia.
CREATE UNIQUE INDEX IF NOT EXISTS uq_cita_vehiculo_turno
ON taller.citas (id_vehiculo, fecha, turno)
WHERE estado IN ('PROGRAMADA', 'CONFIRMADA', 'EN_PROCESO');

COMMIT;

-- Diagnostico opcional despues de confirmar:
-- SELECT id_cita, fecha, turno, estado FROM taller.citas
-- WHERE fecha < CURRENT_DATE AND estado IN ('PROGRAMADA', 'CONFIRMADA');
