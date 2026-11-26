# Deployment Guide

## Local process

Set a strong `SPRINTFORGE_TOKEN_SECRET`, choose a writable database path, and run `PYTHONPATH=src python -m sprintforge`. Place a TLS-enabled reverse proxy in front of the process for any non-local deployment.

## Container deployment

The provided image runs as a non-root user, writes only to `/app/data`, exposes port 8080, and includes an HTTP health check. Mount persistent storage at `/app/data` and inject the token secret through the deployment platform's secret manager.

## Production recommendations

- Terminate TLS at a managed load balancer or reverse proxy.
- Restrict allowed origins instead of using the development wildcard CORS response.
- Back up the SQLite volume and test restoration regularly.
- For multiple replicas, migrate the repository implementation to PostgreSQL.
- Export structured logs to a centralized system.
- Rotate the token signing secret with an overlap strategy or key identifiers.
- Add an external rate limiter before exposing authentication endpoints publicly.

## AWS reference topology

For a low-volume deployment, run the container on a single EC2 instance in a private subnet behind an Application Load Balancer. Store backups in S3, metrics in CloudWatch, and the signing secret in Secrets Manager. For horizontal scaling, move data to Amazon RDS for PostgreSQL and deploy the container on ECS Fargate.

