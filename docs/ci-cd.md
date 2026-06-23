# CI/CD and AWS ECS deployment

## Flow

```mermaid
flowchart LR
    PR["Pull request or main push"] --> CI["CI: lint, tests, frontend checks, Docker builds"]
    CI -->|"main and successful"| Gate["Deploy workflow quality gate"]
    Manual["Manual dispatch from main"] --> Gate
    Gate --> OIDC["GitHub OIDC assumes AWS role"]
    OIDC --> ECR["Build and push backend + frontend images"]
    ECR --> Render["Render ECS task definition with SHA images"]
    Render --> ECS["Force new ECS deployment and wait stable"]
    ECS --> Logs["CloudWatch logs and health checks"]
```

`CI` runs for pull requests and pushes to `main`. It runs backend Ruff checks and pytest, validates frontend dependencies and compilation, validates Compose, and builds both Docker images. Type checking is intentionally optional: add a mypy job only after a maintained type-checking configuration is introduced.

`Deploy ECS` runs after a successful CI workflow on `main` or by manual dispatch from `main`. In both cases it repeats the lint/test/build quality gate, so a manual click cannot bypass tests. It uses an OIDC identity token and does not use AWS access keys.

## Required AWS resources

1. Two private ECR repositories: one backend and one frontend.
2. ECS Fargate cluster and ECS service using [ecs-task-definition.json](../infra/aws/ecs-task-definition.json).
3. An application load balancer/target group, VPC, private subnets, and least-privilege security groups.
4. PostgreSQL with pgvector and Redis reachable from the ECS task; managed services are recommended.
5. SSM Parameter Store SecureString values or Secrets Manager values for database URL, Redis URL, and JWT secret.
6. CloudWatch Logs group `/ecs/leadops-ai-agent`, with explicit retention and alarms for task failures, 5xx responses, and unhealthy targets.
7. GitHub OIDC provider and a deployment role. Attach [iam-oidc-trust-policy.json](../infra/aws/iam-oidc-trust-policy.json) and scope [iam-oidc-policy.json](../infra/aws/iam-oidc-policy.json) to the two actual ECR repositories and task roles.

The ECS execution role also needs permission to read the task's SSM/Secrets Manager values and to write CloudWatch logs. Keep those permissions separate from the GitHub deployment role.

## GitHub configuration

Use repository **variables** for non-sensitive deployment identifiers:

| Variable | Value |
| --- | --- |
| `AWS_REGION` | AWS region, such as `ap-south-1` |
| `ECR_BACKEND_REPOSITORY` | Backend ECR repository name |
| `ECR_FRONTEND_REPOSITORY` | Frontend ECR repository name |
| `ECS_CLUSTER` | ECS cluster name or ARN |
| `ECS_SERVICE` | ECS service name or ARN |
| `ECS_TASK_DEFINITION` | Repository path to the task template, normally `infra/aws/ecs-task-definition.json` |
| `CONTAINER_NAME` | Backend container name, normally `backend` |

Use a repository **secret** for:

| Secret | Value |
| --- | --- |
| `AWS_ROLE_TO_ASSUME` | IAM role ARN trusted by GitHub OIDC |

The original requested names are all documented above. Although `AWS_ROLE_TO_ASSUME` is an ARN rather than a credential, keeping it as a secret is a conservative repository setting. Do not create `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY`; OIDC replaces them. Never store database URLs, JWT secrets, provider keys, or production passwords in GitHub variables—keep them in AWS SSM/Secrets Manager and inject them into the ECS task role at runtime.

## Triggering a deployment

Open **Actions → Deploy ECS → Run workflow** and select `main`, or merge a successful CI revision to `main`. The workflow pushes images tagged with the immutable commit SHA and additionally tags `latest` only for `main`. It registers the rendered task definition, forces a new deployment, then waits for ECS service stability.

## Rollback

1. Find the prior healthy task-definition revision or prior commit SHA in ECS/ECR.
2. Update the ECS service to that task-definition revision and force a new deployment:

```bash
aws ecs update-service --cluster <cluster> --service <service> --task-definition <previous-task-definition-arn> --force-new-deployment
aws ecs wait services-stable --cluster <cluster> --services <service>
```

3. Confirm target health, `/health`, `/ready`, and CloudWatch logs.
4. If the incident includes a migration, use a forward corrective migration; do not roll back a database schema blindly.
