# AWS Serverless Cost Estimate (`us-east-1`)

> Free access for visitors does **not** mean zero hosting cost for the operator.

## Assumptions

- Region: `us-east-1` (N. Virginia)
- Reference pricing date: `2026-12` (standard published AWS on-demand pay-per-request tiers; verify current values at [aws.amazon.com/pricing](https://aws.amazon.com/pricing/) prior to provisioning)
- Zero idle servers, zero NAT gateways, static UI + precomputed JSON served from private S3 behind CloudFront OAC.
- Cache hit ratio assumed ~85% at CloudFront edge for static reports.
- Average visitor loads ~6 pages and ~2 dynamic API requests per visit.

## Monthly Estimate by Traffic Tier (USD)

| Service | 1,000 Visitors/mo | 25,000 Visitors/mo | 250,000 Visitors/mo | Pricing Basis |
| --- | --- | --- | --- | --- |
| S3 (static UI + immutable evidence snapshots, ~2–20 GB) | \$0.10 | \$0.50 | \$2.50 | \$0.023/GB-month + PUT/GET |
| CloudFront (HTTPS egress + requests, free tier excluded) | \$0.05 | \$1.20 | \$12.50 | \$0.085/GB egress + \$0.0075/10k HTTPS reqs |
| API Gateway HTTP API v2 | \$0.01 | \$0.05 | \$0.50 | \$1.00 / million requests |
| AWS Lambda (API + 6h SQS worker, Python 3.12) | \$0.00 | \$0.05 | \$0.40 | Free tier covers initial 1M reqs & 400k GB-s |
| DynamoDB On-Demand (`PAY_PER_REQUEST` + PITR) | \$0.25 | \$1.00 | \$4.50 | Reads/writes + ~\$0.20/GB-mo PITR storage |
| EventBridge Scheduler + SQS + DLQ | \$0.00 | \$0.02 | \$0.05 | Free tier covers 1M SQS reqs/mo |
| CloudWatch Logs & 4 Alarms | \$0.40 | \$0.80 | \$2.00 | \$0.10/alarm/mo + finite 30–90d log retention |
| **Estimated Total** | **~\$0.81 / mo** | **~\$3.62 / mo** | **~\$22.45 / mo** | AWS Budget alerts set at 80% of \$15 (dev) / \$50 (prod) |

## Cost Safety Controls

- Zero NAT Gateways (avoids ~\$32+/mo fixed baseline).
- Reserved Lambda concurrency caps (`10` API / `5` worker).
- API Gateway HTTP API stage throttling (`10 req/s` dev, `50 req/s` prod).
- Finite CloudWatch Log retention (`30d` dev, `90d` prod).
- `AWS::Budgets::Budget` notifications wired at 80% actual spend.
