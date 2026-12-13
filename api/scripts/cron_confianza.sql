-- Ejecutar en Supabase SQL Editor después de desplegar la API.
-- Usa el mismo secreto cron_secreto de Supabase Vault que cron_notificaciones.sql.
create extension if not exists pg_cron with schema pg_catalog;
create extension if not exists pg_net with schema extensions;

-- Medianoche de Bogotá (05:00 UTC). Ejecutarlo otra vez actualiza el job por nombre.
select cron.schedule(
  'emparejar-confianza',
  '0 5 * * *',
  $cron$
  select net.http_post(
    url := 'https://cuidadores-api.vercel.app/v1/interno/confianza/emparejar',
    headers := jsonb_build_object(
      'Content-Type', 'application/json',
      'X-Cron-Secreto', (select decrypted_secret from vault.decrypted_secrets where name = 'cron_secreto')
    ),
    body := '{}'::jsonb,
    timeout_milliseconds := 55000
  ) as request_id;
  $cron$
);
