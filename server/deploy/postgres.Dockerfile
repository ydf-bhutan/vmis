FROM postgres:17-bookworm
COPY deploy/postgres-init.sql /docker-entrypoint-initdb.d/10-vmis.sql
COPY deploy/postgres-audit-roles.sql /docker-entrypoint-initdb.d/20-vmis-audit-roles.sql
