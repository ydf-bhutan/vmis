FROM postgres:17-bookworm
COPY deploy/postgres-init.sql /docker-entrypoint-initdb.d/10-vmis.sql
