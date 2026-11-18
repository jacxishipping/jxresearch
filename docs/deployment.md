# Production Deployment (AWS us-east-2)

## Environments
Terraform roots are isolated under:
- `infrastructure/terraform/environments/dev`
- `infrastructure/terraform/environments/staging`
- `infrastructure/terraform/environments/prod`

## Plan Before Apply
Never apply without reviewing the Terraform plan and verifying AWS credentials:
```bash
cd infrastructure/terraform/environments/prod
terraform init
terraform plan -out=tfplan
```

## Container Stack
1. Build and push API/worker (`Dockerfile`) and dashboard (`infrastructure/docker/Dockerfile.dashboard`) images to ECR.
2. Run `alembic upgrade head` against RDS PostgreSQL 16 (with `pgvector` extension).
3. Store `GEMINI_API_KEY`, `FIRECRAWL_API_KEY`, `GITHUB_TOKEN`, `OIDC_*`, and `API_KEY_PEPPER` in AWS Secrets Manager.
