
-- Datos mínimos de apoyo (si no existen)
INSERT INTO entidad_emisora(nombre)
SELECT 'Ministerio del Trabajo' WHERE NOT EXISTS (SELECT 1 FROM entidad_emisora);

SELECT pg_size_pretty(pg_database_size(current_database())) AS tamano_antes;

-- Normas (textos con longitudes representativas: título ~130, descripción ~400 caracteres)
INSERT INTO norma(id_tipo_norma,numero,anio,id_entidad_emisora,titulo,descripcion,
                  articulos_que_aplican,exigencia_legal,registros_evidencia_tipo,
                  id_estado_vigencia,id_frecuencia_seguimiento,responsable_cargo,id_usuario_responsable)
SELECT (SELECT min(id_tipo_norma) FROM tipo_norma), g::text, 1990+(g%35),
       (SELECT min(id_entidad) FROM entidad_emisora),
       md5(g::text)||' '||repeat('titulo normativo ',6),
       repeat('descripcion de la norma legal ',14), repeat('articulos aplicables ',10),
       repeat('exigencia legal de la norma ',11), repeat('registro documental ',5),
       (SELECT min(id_estado_vigencia) FROM estado_vigencia),
       (SELECT min(id_frecuencia) FROM frecuencia_seguimiento),
       'Coordinador SST', (SELECT min(id_usuario) FROM usuario)
FROM generate_series(1,:normas) g;

-- Versiones anteriores de cada norma
INSERT INTO version_norma(id_norma,numero_version,contenido_anterior)
SELECT n.id_norma, v, jsonb_build_object('titulo',n.titulo,'descripcion',n.descripcion,
                                         'exigencia_legal',n.exigencia_legal)
FROM norma n, generate_series(1,:vers) v;

-- Seguimientos de cumplimiento por norma
INSERT INTO seguimiento_cumplimiento(id_norma,id_estado_cumplimiento,nombre_responsable,
       fecha_evaluacion,acciones_realizadas,acciones_mejora,id_usuario_registro)
SELECT n.id_norma,(SELECT min(id_estado_cumplimiento) FROM estado_cumplimiento),
       'Responsable SST', CURRENT_DATE - s, repeat('accion ejecutada ',14),
       repeat('accion de mejora ',14),(SELECT min(id_usuario) FROM usuario)
FROM norma n, generate_series(1,:seg) s;

-- Artículos por norma
INSERT INTO articulo_aplicable(id_norma,numero_articulo,descripcion,obligacion_impuesta,id_estado_cumplimiento)
SELECT n.id_norma,a::text,repeat('descripcion del articulo ',12),repeat('obligacion impuesta ',10),
       (SELECT min(id_estado_cumplimiento) FROM estado_cumplimiento)
FROM norma n, generate_series(1,:arts) a;

-- Evidencias por norma (solo metadatos: el archivo se guarda en disco, no en la BD)
INSERT INTO evidencia(id_articulo,nombre_archivo,ruta_archivo,tipo_archivo,tamano_bytes,id_usuario_carga)
SELECT a.id_articulo,'evidencia_'||e||'.pdf',
       'C:\Users\Unimayor\NormaLAB\evidencias\'||a.id_articulo||'_'||e||'.pdf','pdf',500000,
       (SELECT min(id_usuario) FROM usuario)
FROM (SELECT id_articulo, row_number() OVER (PARTITION BY id_norma ORDER BY id_articulo) rn
      FROM articulo_aplicable) a, generate_series(1,:evid) e
WHERE a.rn = 1;

-- Acciones correctivas
INSERT INTO accion_correctiva(codigo,id_norma,descripcion,id_estado_accion,nombre_responsable,
                              fecha_compromiso,id_usuario_registro)
SELECT 'AC-'||g, (g % :normas)+1, repeat('descripcion de la accion correctiva ',8),
       (SELECT min(id_estado_accion) FROM estado_accion_correctiva),'Responsable',
       CURRENT_DATE+30,(SELECT min(id_usuario) FROM usuario)
FROM generate_series(1,:acc) g;

-- Registros del log de auditoría
INSERT INTO log_auditoria(id_usuario,tipo_operacion,entidad_afectada,id_entidad_afectada,
                          descripcion_registro,detalle,fecha_hora)
SELECT (SELECT min(id_usuario) FROM usuario),'EDICION','norma',(g % :normas)+1,
       repeat('descripcion del registro ',8),
       jsonb_build_object('campo','estado','anterior','Vigente','nuevo','Derogada','usuario','responsable'),
       NOW() - (g||' minutes')::interval
FROM generate_series(1,:logs) g;

CHECKPOINT;
VACUUM ANALYZE;

-- RESULTADOS
SELECT pg_size_pretty(pg_database_size(current_database())) AS tamano_despues;

SELECT relname AS tabla,
       pg_size_pretty(pg_total_relation_size(c.oid)) AS tamano
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'r'
ORDER BY pg_total_relation_size(c.oid) DESC LIMIT 8;