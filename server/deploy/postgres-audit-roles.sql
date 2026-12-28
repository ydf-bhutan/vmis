-- Create or update the runtime logins that keep the audit history worker-only.
-- Runs on a new cluster. On an existing one, run it as the superuser; see
-- docs/AUDIT_LOGGING.md. The release job grants table privileges.
\set ON_ERROR_STOP on
\set app_password ''
\set audit_password ''
\getenv app_password VMIS_APP_DATABASE_PASSWORD
\getenv audit_password VMIS_AUDIT_DATABASE_PASSWORD
SELECT :'app_password' <> '' AND :'audit_password' <> '' AS split_roles \gset
\if :split_roles
SELECT format('CREATE ROLE %I', name)
FROM unnest(ARRAY['vmis_app', 'vmis_audit']) AS name
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = name) \gexec
ALTER ROLE vmis_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS
    PASSWORD :'app_password';
ALTER ROLE vmis_audit LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS
    PASSWORD :'audit_password';
\else
\echo 'Audit roles skipped: set both runtime database passwords to create them.'
\endif
