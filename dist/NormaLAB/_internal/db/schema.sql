-- =====================================================================
-- NormaLAB — Esquema único de base de datos (PostgreSQL)
-- =====================================================================
-- En la versión portable este archivo lo ejecuta automáticamente
-- db/servidor_local.py la primera vez que se abre la aplicación.
-- Los cambios posteriores a bases ya creadas se aplican con las
-- migraciones de db/servidor_local.py (_MIGRACIONES).
--
-- Credenciales de acceso al sistema tras ejecutar:
--   Usuario: Responsable SG-SST  →  contraseña: responsable123
--   Usuario: Auditoría           →  contraseña: auditoria123
-- =====================================================================

-- ── Extensión ────────────────────────────────────────────────────────────────
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ── 1. Roles y usuarios ───────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS rol (
    id_rol     SERIAL PRIMARY KEY,
    nombre_rol VARCHAR(30) NOT NULL UNIQUE
        CHECK (nombre_rol IN ('Responsable', 'Auditoría'))
);

CREATE TABLE IF NOT EXISTS usuario (
    id_usuario      SERIAL PRIMARY KEY,
    nombre_usuario  VARCHAR(50)  NOT NULL UNIQUE,
    nombre_completo VARCHAR(150) NOT NULL,
    contrasena_hash VARCHAR(255) NOT NULL,
    id_rol          INTEGER      NOT NULL REFERENCES rol(id_rol),
    activo          BOOLEAN      NOT NULL DEFAULT TRUE,
    fecha_creacion  TIMESTAMP    NOT NULL DEFAULT NOW(),
    ultimo_acceso   TIMESTAMP
);

-- ── 2. Catálogos ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS tipo_norma (
    id_tipo_norma SERIAL PRIMARY KEY,
    nombre_tipo   VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS entidad_emisora (
    id_entidad SERIAL PRIMARY KEY,
    nombre     VARCHAR(250) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS estado_vigencia (
    id_estado_vigencia SERIAL PRIMARY KEY,
    nombre_estado      VARCHAR(20) NOT NULL UNIQUE
        CHECK (nombre_estado IN ('Vigente', 'Derogada', 'Modificada'))
);

CREATE TABLE IF NOT EXISTS estado_cumplimiento (
    id_estado_cumplimiento SERIAL PRIMARY KEY,
    nombre_estado          VARCHAR(30) NOT NULL UNIQUE
        CHECK (nombre_estado IN ('Cumple', 'No Cumple', 'En Proceso', 'No Aplica'))
);

CREATE TABLE IF NOT EXISTS frecuencia_seguimiento (
    id_frecuencia     SERIAL PRIMARY KEY,
    nombre_frecuencia VARCHAR(40) NOT NULL UNIQUE
);

-- ── 3. Gestión normativa ──────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS norma (
    id_norma                  SERIAL PRIMARY KEY,
    id_tipo_norma             INTEGER      NOT NULL REFERENCES tipo_norma(id_tipo_norma),
    numero                    VARCHAR(30)  NOT NULL,
    anio                      INTEGER      NOT NULL CHECK (anio >= 1900),
    id_entidad_emisora        INTEGER      NOT NULL REFERENCES entidad_emisora(id_entidad),
    titulo                    VARCHAR(400) NOT NULL,
    descripcion               TEXT,
    articulos_que_aplican     TEXT,
    exigencia_legal           TEXT,
    registros_evidencia_tipo  TEXT,
    id_estado_vigencia        INTEGER      NOT NULL REFERENCES estado_vigencia(id_estado_vigencia),
    fecha_vigencia            DATE,
    id_frecuencia_seguimiento INTEGER      REFERENCES frecuencia_seguimiento(id_frecuencia),
    responsable_cargo         VARCHAR(200),
    id_usuario_responsable    INTEGER      REFERENCES usuario(id_usuario),
    fecha_registro            TIMESTAMP    NOT NULL DEFAULT NOW(),
    fecha_ultima_evaluacion   DATE,
    UNIQUE (id_tipo_norma, numero, anio)
);
CREATE INDEX IF NOT EXISTS idx_norma_titulo
    ON norma USING GIN (to_tsvector('spanish', titulo));

CREATE TABLE IF NOT EXISTS version_norma (
    id_version        SERIAL PRIMARY KEY,
    id_norma          INTEGER NOT NULL REFERENCES norma(id_norma) ON DELETE CASCADE,
    numero_version    INTEGER NOT NULL,
    contenido_anterior JSONB  NOT NULL,
    fecha_version     TIMESTAMP NOT NULL DEFAULT NOW(),
    UNIQUE (id_norma, numero_version)
);

-- ── 4. Seguimiento de cumplimiento ────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS seguimiento_cumplimiento (
    id_seguimiento         SERIAL  PRIMARY KEY,
    id_norma               INTEGER NOT NULL REFERENCES norma(id_norma) ON DELETE CASCADE,
    id_estado_cumplimiento INTEGER NOT NULL REFERENCES estado_cumplimiento(id_estado_cumplimiento),
    nombre_responsable     VARCHAR(150),
    fecha_evaluacion       DATE      NOT NULL DEFAULT CURRENT_DATE,
    acciones_realizadas    TEXT,     -- "Acciones ejecutadas" (estado Cumple / En Proceso)
    acciones_mejora        TEXT,     -- "Acciones de mejora" (estado No Cumple)
    id_usuario_registro    INTEGER   NOT NULL REFERENCES usuario(id_usuario),
    fecha_registro         TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_seguimiento_norma
    ON seguimiento_cumplimiento (id_norma, fecha_evaluacion DESC);

-- ── 5. Artículos aplicables ───────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS articulo_aplicable (
    id_articulo           SERIAL  PRIMARY KEY,
    id_norma              INTEGER NOT NULL REFERENCES norma(id_norma) ON DELETE CASCADE,
    numero_articulo       VARCHAR(30)  NOT NULL,
    descripcion           TEXT         NOT NULL,
    obligacion_impuesta   TEXT,
    id_estado_cumplimiento INTEGER NOT NULL REFERENCES estado_cumplimiento(id_estado_cumplimiento),
    fecha_evaluacion      DATE,
    id_usuario_responsable INTEGER REFERENCES usuario(id_usuario),
    UNIQUE (id_norma, numero_articulo)
);

-- ── 6. Evidencias ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS evidencia (
    id_evidencia    SERIAL  PRIMARY KEY,
    id_articulo     INTEGER NOT NULL REFERENCES articulo_aplicable(id_articulo) ON DELETE CASCADE,
    nombre_archivo  VARCHAR(255) NOT NULL,
    ruta_archivo    VARCHAR(500) NOT NULL,
    tipo_archivo    VARCHAR(10)  NOT NULL,
    tamano_bytes    BIGINT       NOT NULL CHECK (tamano_bytes > 0),
    fecha_carga     TIMESTAMP    NOT NULL DEFAULT NOW(),
    id_usuario_carga INTEGER     NOT NULL REFERENCES usuario(id_usuario)
);

-- ── 7. Acciones correctivas ───────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS estado_accion_correctiva (
    id_estado_accion SERIAL PRIMARY KEY,
    nombre_estado    VARCHAR(20) NOT NULL UNIQUE
        CHECK (nombre_estado IN ('Abierta', 'En Proceso', 'Cerrada', 'Vencida'))
);

CREATE TABLE IF NOT EXISTS accion_correctiva (
    id_accion                  SERIAL  PRIMARY KEY,
    codigo                     VARCHAR(20)  NOT NULL UNIQUE,
    id_norma                   INTEGER      NOT NULL REFERENCES norma(id_norma) ON DELETE CASCADE,
    -- La acción correctiva se hace SOBRE un seguimiento con estado 'No Cumple'
    id_seguimiento             INTEGER      REFERENCES seguimiento_cumplimiento(id_seguimiento),
    id_articulo                INTEGER      REFERENCES articulo_aplicable(id_articulo),
    articulo_relacionado_texto VARCHAR(200),
    descripcion                TEXT         NOT NULL,
    id_estado_accion           INTEGER      NOT NULL REFERENCES estado_accion_correctiva(id_estado_accion),
    nombre_responsable         VARCHAR(150),
    fecha_apertura             DATE         NOT NULL DEFAULT CURRENT_DATE,
    fecha_compromiso           DATE         NOT NULL,
    fecha_cierre               DATE,
    id_usuario_responsable     INTEGER      REFERENCES usuario(id_usuario),
    id_usuario_registro        INTEGER      NOT NULL REFERENCES usuario(id_usuario)
);

CREATE INDEX IF NOT EXISTS idx_accion_seguimiento
    ON accion_correctiva (id_seguimiento);

-- ── 8. Auditoría ──────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS log_auditoria (
    id_log             BIGSERIAL PRIMARY KEY,
    id_usuario         INTEGER   NOT NULL REFERENCES usuario(id_usuario),
    tipo_operacion     VARCHAR(20) NOT NULL
        CHECK (tipo_operacion IN ('CREACION','EDICION','ELIMINACION','CONSULTA','LOGIN','LOGOUT')),
    entidad_afectada   VARCHAR(50)  NOT NULL,
    id_entidad_afectada INTEGER,
    descripcion_registro VARCHAR(300),
    detalle            JSONB,
    fecha_hora         TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_log_fecha    ON log_auditoria (fecha_hora DESC);
CREATE INDEX IF NOT EXISTS idx_log_entidad  ON log_auditoria (entidad_afectada);

-- ── 9. Reportes generados ─────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS reporte_generado (
    id_reporte       SERIAL PRIMARY KEY,
    tipo_reporte     VARCHAR(60) NOT NULL,
    formato          VARCHAR(10) NOT NULL CHECK (formato IN ('XLSX','PDF')),
    fecha_desde      DATE,
    fecha_hasta      DATE,
    ruta_archivo     VARCHAR(500) NOT NULL,
    id_usuario       INTEGER     NOT NULL REFERENCES usuario(id_usuario),
    fecha_generacion TIMESTAMP   NOT NULL DEFAULT NOW()
);

-- =====================================================================
-- DATOS DE REFERENCIA (INSERT OR IGNORE duplicados)
-- =====================================================================
INSERT INTO rol (nombre_rol) VALUES ('Responsable') ON CONFLICT DO NOTHING;
INSERT INTO rol (nombre_rol) VALUES ('Auditoría')   ON CONFLICT DO NOTHING;

INSERT INTO estado_vigencia (nombre_estado) VALUES
    ('Vigente'), ('Derogada'), ('Modificada')
ON CONFLICT DO NOTHING;

INSERT INTO estado_cumplimiento (nombre_estado) VALUES
    ('Cumple'), ('No Cumple'), ('En Proceso'), ('No Aplica')
ON CONFLICT DO NOTHING;

INSERT INTO estado_accion_correctiva (nombre_estado) VALUES
    ('Abierta'), ('En Proceso'), ('Cerrada'), ('Vencida')
ON CONFLICT DO NOTHING;

INSERT INTO tipo_norma (nombre_tipo) VALUES
    ('Ley'), ('Decreto'), ('Resolución'), ('Circular'), ('Guía')
ON CONFLICT DO NOTHING;

INSERT INTO frecuencia_seguimiento (nombre_frecuencia) VALUES
    ('Mensual'), ('Trimestral'), ('Semestral'), ('Anual'), ('Permanente'), ('Cada evento')
ON CONFLICT DO NOTHING;

-- =====================================================================
-- USUARIOS DEL SISTEMA
-- =====================================================================
INSERT INTO usuario (nombre_usuario, nombre_completo, contrasena_hash, id_rol, activo)
VALUES (
    'responsable',
    'Responsable SG-SST',
    'responsable123',
    (SELECT id_rol FROM rol WHERE nombre_rol = 'Responsable'),
    TRUE
) ON CONFLICT (nombre_usuario) DO UPDATE
    SET contrasena_hash = EXCLUDED.contrasena_hash,
        activo          = TRUE;

INSERT INTO usuario (nombre_usuario, nombre_completo, contrasena_hash, id_rol, activo)
VALUES (
    'auditoria',
    'Usuario Auditoría',
    'auditoria123',
    (SELECT id_rol FROM rol WHERE nombre_rol = 'Auditoría'),
    TRUE
) ON CONFLICT (nombre_usuario) DO UPDATE
    SET contrasena_hash = EXCLUDED.contrasena_hash,
        activo          = TRUE;

-- =====================================================================
-- VERIFICACIÓN FINAL
-- =====================================================================
SELECT u.nombre_usuario, u.nombre_completo, u.contrasena_hash,
       r.nombre_rol, u.activo
FROM usuario u
JOIN rol r ON r.id_rol = u.id_rol
ORDER BY u.id_usuario;
