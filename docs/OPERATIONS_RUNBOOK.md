# Operations Runbook

## 1. Local Development (Zero AWS Required)

```bash
python3.12 -m venv .venv
.venv/bin/pip install -e "packages/engine[dev]"
make check
.venv/bin/python scripts/generate_demo_bundle.py
.venv/bin/openmizan serve-local --port 8000
```

In a second terminal, run the static web app or preview build:

```bash
pnpm --dir apps/web install
pnpm --dir apps/web run build
pnpm --dir apps/web run preview
```

## 2. Dry-Run CDK Synthesis (No AWS Credentials Required)

```bash
pnpm --dir infra/cdk install
pnpm --dir infra/cdk run typecheck
pnpm --dir infra/cdk run test
pnpm --dir infra/cdk run synth
```

## 3. Authorized Dev / Prod Deployment (Owner Setup Required)

1. Bootstrap AWS account & region (`cdk bootstrap aws://<ACCOUNT>/us-east-1`).
2. Deploy `OidcDeployStack` for `dev` and `prod` environments and set GitHub Environment variable `AWS_DEPLOY_ROLE_ARN` on each environment (`prod` with required reviewer approval).
3. Run `.github/workflows/deploy.yml` against `dev`, smoke-test `/health`, `/v1/search?q=AAPL`, and CloudFront UI in both EN LTR and AR RTL.
4. Promote the **same immutable commit SHA** to `prod`.

## 4. Dead-Letter Queue (DLQ) Replay

- `DlqDepthAlarm` fires when `IngestionDlq` has >= 1 visible message.
- Inspect failed messages (`aws sqs receive-message --queue-url <DLQ_URL>`), verify oversized filing cap (`25 MiB`) or transient upstream issue.
- Fix root cause, then redrive from DLQ back to `IngestionQueue` via SQS StartMessageMoveTask (idempotency keys safely deduplicate retries).

## 5. Point-in-Time Restore (PITR) & Rollback

- **Web / API Rollback**: Revert squash commit on `main` or redeploy the previous immutable SemVer release tag (e.g., `v0.1.0`) and invalidate CloudFront `/*`.
- **DynamoDB Restore**: Use `aws dynamodb restore-table-to-point-in-time` to recover metadata state (PITR is enabled in `OpenMizanStack`).
- **Evidence Snapshots**: Both S3 buckets have `versioned: true` and `RemovalPolicy.RETAIN`; historical snapshots remain intact across reverts.

## 6. Safe Teardown (Preserves Retained Evidence)

```bash
cdk destroy OpenMizan-dev
```

Because `StaticWebBucket`, `EvidenceSnapshotBucket`, and `MetadataTable` use `RemovalPolicy.RETAIN`, retained source snapshots and metadata survive stack teardown by default.
