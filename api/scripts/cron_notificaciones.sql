-- Cron del despacho de avisos (HAC-26, SPEC §3 y §5.1).
--
-- Cada hora, Supabase (pg_cron + pg_net) llama POST /v1/interno/notificaciones/despachar en la API de Vercel
-- con el encabezado X-Cron-Secreto. La API crea el recordatorio diario y el aviso de racha en riesgo que tocan
-- a esa hora de Bogotá y manda los push.
--
-- NO lo corren la CI ni las migraciones: se pega una vez en Supabase → SQL Editor, después de desplegar la API.
-- El secreto NUNCA se escribe en este archivo: se lee de Supabase Vault en cada corrida.
--
-- Antes de correrlo:
--   1. Generar el secreto, p. ej. `openssl rand -hex 32`.
--   2. Vercel → proyecto cuidadores-api → Environment Variables: CRON_SECRETO = ese valor (y redesplegar).
--   3. Supabase → SQL Editor, una sola vez y sin guardar la consulta (o Project Settings → Vault → Add new secret):
--        select vault.create_secret('<el mismo valor>', 'cron_secreto', 'X-Cron-Secreto del despacho de avisos');
--
-- Probar a mano (sin esperar la hora):
--   select net.http_post(
--     url := 'https://cuidadores-api.vercel.app/v1/interno/notificaciones/despachar',
--     headers := jsonb_build_object('Content-Type', 'application/json', 'X-Cron-Secreto',
--                                   (select decrypted_secret from vault.decrypted_secrets where name = 'cron_secreto')),
--     body := '{}'::jsonb, timeout_milliseconds := 55000);
--   -- unos segundos después: status_code 200 y los conteos en content
--   select id, status_code, content, error_msg, created from net._http_response order by created desc limit 5;
--
-- Revisar:   select * from cron.job_run_details where jobname = 'despachar-notificaciones'
--              order by start_time desc limit 10;
-- Apagarlo:  select cron.unschedule('despachar-notificaciones');
-- Cambiar el secreto: vault.update_secret con el id de `cron_secreto` y el valor nuevo, y el mismo valor en Vercel.

create extension if not exists pg_cron with schema pg_catalog;
create extension if not exists pg_net with schema extensions;

-- pg_cron usa UTC; la API calcula la hora de Bogotá. Con el mismo nombre, volver a correrlo reemplaza el job.
select cron.schedule(
  'despachar-notificaciones',
  '0 * * * *',
  $cron$
  select net.http_post(
    url := 'https://cuidadores-api.vercel.app/v1/interno/notificaciones/despachar',
    headers := jsonb_build_object(
      'Content-Type', 'application/json',
      'X-Cron-Secreto', (select decrypted_secret from vault.decrypted_secrets where name = 'cron_secreto')
    ),
    body := '{}'::jsonb,
    -- El despacho manda los push antes de responder: más que los 5 s que pg_net espera por defecto.
    timeout_milliseconds := 55000
  ) as request_id;
  $cron$
);
