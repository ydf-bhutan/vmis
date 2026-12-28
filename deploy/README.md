# Deployment files

Supporting files for the production backend stack in [compose.production.yml](../compose.production.yml). Follow the [deployment guide](../docs/DEPLOYMENT.md) for the full procedure.

| File | Purpose |
| --- | --- |
| [coolify.env.example](coolify.env.example) | Template for the production environment variables |
| [redis.Dockerfile](redis.Dockerfile) | Production Redis image |
| [redis-production.sh](redis-production.sh) | Redis startup script |

The PostgreSQL and ClamAV images are in [server/deploy](../server/deploy).

Keep real values in the hosting platform's secret settings. Never commit a completed environment file. To check the Compose file without starting anything, run this from the repository root:

```sh
docker compose --env-file deploy/coolify.env.example -f compose.production.yml config --quiet
```
