# Restore drill

Run this once before the first paying customer and at least once per quarter. Target RPO is 5 minutes using RDS point-in-time recovery; target RTO is 2 hours.

## What is backed up

- Postgres application data: agents, servers, permissions, tool call audit log, budget alerts.
- Terraform state: remote S3 backend with versioning and state locking.
- Application configuration: Secrets Manager secret plus OIDC provider configuration.
- Container images: tagged ECR images referenced by the ECS task definition.

CloudWatch log groups retain 30 days. Audit records in Postgres are the system of record.

## Manual backup

```sh
export PGURL='postgres://mcp:PASSWORD@HOST:5432/mcp'
sh scripts/backup.sh
```

Copy the resulting dump to encrypted object storage with a bucket policy that blocks public access.

## Restore to a scratch database

```sh
export PGURL='postgres://mcp:PASSWORD@SCRATCH_HOST:5432/mcp_restore'
export BACKUP_FILE='./backups/mcp-<timestamp>.dump'
sh scripts/restore.sh
```

Then start the gateway against the scratch database:

```sh
export DATABASE_URL='postgresql+asyncpg://mcp:PASSWORD@SCRATCH_HOST:5432/mcp_restore'
export AUTO_CREATE_SCHEMA='false'
cd gateway && alembic upgrade head
```

## Smoke checks

- `GET /healthz` returns `200`.
- `GET /readyz` returns `200`.
- `GET /v1/agents` returns the restored agents with an admin OIDC token.
- `GET /v1/logs` returns audit rows from the backup.
- One allowed `tools/call` succeeds through a restored API key.
- One denied `tools/call` returns `403` and writes a new audit row.
- Usage totals match the pre-drill screenshot or exported CSV.

## RDS point-in-time recovery

1. Record the incident start time in UTC.
2. Restore the production RDS instance to a new instance at `start_time - 5 minutes`.
3. Run the scratch smoke checks above against the restored instance.
4. Update `DATABASE_URL` in Secrets Manager, then force a new ECS deployment.
5. Keep the original instance isolated for forensics until sign-off.

## Sign-off record

Store the following in the customer's operations folder:

- date and operator
- backup timestamp and restored timestamp
- smoke-check results
- measured RPO and RTO
- follow-up actions and owner
