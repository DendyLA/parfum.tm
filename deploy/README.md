# Parfum TM deploy helpers

## Log rotation

Copy the logrotate configs to the server:

```bash
sudo cp deploy/logrotate/parfum-nginx /etc/logrotate.d/parfum-nginx
sudo cp deploy/logrotate/parfum-backend /etc/logrotate.d/parfum-backend
```

Check without changing files:

```bash
sudo logrotate -d /etc/logrotate.d/parfum-nginx
sudo logrotate -d /etc/logrotate.d/parfum-backend
```

Force rotation once:

```bash
sudo logrotate -f /etc/logrotate.d/parfum-nginx
sudo logrotate -f /etc/logrotate.d/parfum-backend
```

Backend logs are expected in:

```text
/var/www/parfum.tm/backend/logs/*.log
```

If Gunicorn writes to another directory, update `deploy/logrotate/parfum-backend`
before copying it.

## Search log cleanup

Copy the cron config to the server:

```bash
sudo cp deploy/cron/cleanup-search-logs /etc/cron.d/cleanup-search-logs
sudo chmod 644 /etc/cron.d/cleanup-search-logs
```

It runs daily at 03:15 and deletes search logs older than 30 days.
