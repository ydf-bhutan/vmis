FROM redis:8-alpine
COPY redis-production.sh /usr/local/bin/vmis-redis-production.sh
CMD ["/bin/sh", "/usr/local/bin/vmis-redis-production.sh"]
