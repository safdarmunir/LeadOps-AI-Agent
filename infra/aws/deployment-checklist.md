# AWS deployment checklist

- [ ] Create private ECR repositories for backend and frontend.
- [ ] Create an ECS Fargate cluster, service, task execution role, task role, VPC/subnets/security groups, and an ALB/target group for the frontend container.
- [ ] Provision PostgreSQL with pgvector support and Redis; do not use the local Compose database for production.
- [ ] Store `DATABASE_URL`, `REDIS_URL`, and `JWT_SECRET_KEY` as encrypted SSM Parameter Store SecureString values or Secrets Manager entries.
- [ ] Replace every `<...>` placeholder in `ecs-task-definition.json`, including CloudWatch region and account identifiers.
- [ ] Create the `/ecs/leadops-ai-agent` CloudWatch Logs group with a retention policy.
- [ ] Add GitHub's `token.actions.githubusercontent.com` OIDC provider and create a deployment role with the trust and permissions policies in this directory.
- [ ] Configure the required GitHub Actions variables/secrets listed in `docs/ci-cd.md`.
- [ ] Protect the GitHub `production` environment with reviewers if an approval gate is desired.
- [ ] Run CI on the exact revision before triggering a deployment.
- [ ] Confirm ECS service stability, ALB health checks, `/health`, `/ready`, and CloudWatch logs after deployment.
