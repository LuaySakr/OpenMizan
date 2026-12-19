import * as cdk from "aws-cdk-lib";
import * as apigatewayv2 from "aws-cdk-lib/aws-apigatewayv2";
import * as apigatewayv2Integrations from "aws-cdk-lib/aws-apigatewayv2-integrations";
import * as budgets from "aws-cdk-lib/aws-budgets";
import * as cloudfront from "aws-cdk-lib/aws-cloudfront";
import * as origins from "aws-cdk-lib/aws-cloudfront-origins";
import * as cloudwatch from "aws-cdk-lib/aws-cloudwatch";
import * as dynamodb from "aws-cdk-lib/aws-dynamodb";
import * as events from "aws-cdk-lib/aws-events";
import * as targets from "aws-cdk-lib/aws-events-targets";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as lambdaEventSources from "aws-cdk-lib/aws-lambda-event-sources";
import * as logs from "aws-cdk-lib/aws-logs";
import * as s3 from "aws-cdk-lib/aws-s3";
import * as sqs from "aws-cdk-lib/aws-sqs";
import { Construct } from "constructs";

export interface OpenMizanStackProps extends cdk.StackProps {
  envName: string;
  monthlyBudgetUsd?: number;
  alertEmail?: string;
}

export class OpenMizanStack extends cdk.Stack {
  public readonly staticBucket: s3.Bucket;
  public readonly evidenceBucket: s3.Bucket;
  public readonly metadataTable: dynamodb.Table;
  public readonly distribution: cloudfront.Distribution;
  public readonly httpApi: apigatewayv2.HttpApi;
  public readonly ingestionQueue: sqs.Queue;
  public readonly ingestionDlq: sqs.Queue;

  constructor(scope: Construct, id: string, props: OpenMizanStackProps) {
    super(scope, id, props);

    const budgetUsd = props.monthlyBudgetUsd ?? (props.envName === "prod" ? 50 : 15);
    const alertEmail = props.alertEmail ?? "ops@openmizan.org";

    // Private bucket for static bilingual web UI & precomputed permitted reports
    this.staticBucket = new s3.Bucket(this, "StaticWebBucket", {
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      encryption: s3.BucketEncryption.S3_MANAGED,
      enforceSSL: true,
      versioned: true,
      removalPolicy: cdk.RemovalPolicy.RETAIN,
    });

    // Private immutable source evidence snapshot bucket (always RETAIN on teardown)
    this.evidenceBucket = new s3.Bucket(this, "EvidenceSnapshotBucket", {
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      encryption: s3.BucketEncryption.S3_MANAGED,
      enforceSSL: true,
      versioned: true,
      removalPolicy: cdk.RemovalPolicy.RETAIN,
    });

    this.distribution = new cloudfront.Distribution(this, "WebDistribution", {
      defaultRootObject: "index.html",
      defaultBehavior: {
        origin: origins.S3BucketOrigin.withOriginAccessControl(this.staticBucket),
        viewerProtocolPolicy: cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
        responseHeadersPolicy: cloudfront.ResponseHeadersPolicy.SECURITY_HEADERS,
      },
      errorResponses: [
        { httpStatus: 404, responseHttpStatus: 200, responsePagePath: "/index.html" },
      ],
    });

    this.metadataTable = new dynamodb.Table(this, "MetadataTable", {
      partitionKey: { name: "pk", type: dynamodb.AttributeType.STRING },
      sortKey: { name: "sk", type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      pointInTimeRecoverySpecification: { pointInTimeRecoveryEnabled: true },
      removalPolicy: cdk.RemovalPolicy.RETAIN,
    });

    this.ingestionDlq = new sqs.Queue(this, "IngestionDlq", {
      retentionPeriod: cdk.Duration.days(14),
      encryption: sqs.QueueEncryption.SQS_MANAGED,
    });

    this.ingestionQueue = new sqs.Queue(this, "IngestionQueue", {
      visibilityTimeout: cdk.Duration.seconds(120),
      encryption: sqs.QueueEncryption.SQS_MANAGED,
      deadLetterQueue: { queue: this.ingestionDlq, maxReceiveCount: 3 },
    });

    const retention =
      props.envName === "prod" ? logs.RetentionDays.THREE_MONTHS : logs.RetentionDays.ONE_MONTH;

    const apiLogGroup = new logs.LogGroup(this, "ApiLambdaLogs", {
      retention,
      removalPolicy: cdk.RemovalPolicy.DESTROY,
    });

    const workerLogGroup = new logs.LogGroup(this, "WorkerLambdaLogs", {
      retention,
      removalPolicy: cdk.RemovalPolicy.DESTROY,
    });

    const apiHandler = new lambda.Function(this, "ApiHandler", {
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: "index.handler",
      code: lambda.Code.fromInline(
        'import json\ndef handler(event, context):\n    return {"statusCode": 200, "headers": {"content-type": "application/json"}, "body": json.dumps({"status": "ok", "service": "openmizan"})}\n',
      ),
      memorySize: 256,
      timeout: cdk.Duration.seconds(10),
      reservedConcurrentExecutions: 10,
      logGroup: apiLogGroup,
      environment: {
        ENV_NAME: props.envName,
        METADATA_TABLE: this.metadataTable.tableName,
        EVIDENCE_BUCKET: this.evidenceBucket.bucketName,
      },
    });
    this.metadataTable.grantReadData(apiHandler);
    this.evidenceBucket.grantRead(apiHandler);

    const workerHandler = new lambda.Function(this, "WorkerHandler", {
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: "index.handler",
      code: lambda.Code.fromInline(
        'def handler(event, context):\n    return {"batchItemFailures": []}\n',
      ),
      memorySize: 512,
      timeout: cdk.Duration.seconds(60),
      reservedConcurrentExecutions: 5,
      logGroup: workerLogGroup,
      environment: {
        ENV_NAME: props.envName,
        METADATA_TABLE: this.metadataTable.tableName,
        EVIDENCE_BUCKET: this.evidenceBucket.bucketName,
        MAX_FILING_BYTES: "26214400",
      },
    });
    this.metadataTable.grantReadWriteData(workerHandler);
    this.evidenceBucket.grantReadWrite(workerHandler);
    workerHandler.addEventSource(
      new lambdaEventSources.SqsEventSource(this.ingestionQueue, {
        batchSize: 5,
        reportBatchItemFailures: true,
      }),
    );

    // Scheduled incremental ingestion trigger (EventBridge -> SQS)
    new events.Rule(this, "IncrementalIngestionSchedule", {
      schedule: events.Schedule.rate(cdk.Duration.hours(6)),
      targets: [new targets.SqsQueue(this.ingestionQueue)],
    });

    this.httpApi = new apigatewayv2.HttpApi(this, "OpenMizanHttpApi", {
      apiName: `openmizan-api-${props.envName}`,
    });
    const defaultStage = this.httpApi.defaultStage?.node.defaultChild as apigatewayv2.CfnStage;
    defaultStage.defaultRouteSettings = {
      throttlingBurstLimit: props.envName === "prod" ? 100 : 25,
      throttlingRateLimit: props.envName === "prod" ? 50 : 10,
    };

    this.httpApi.addRoutes({
      path: "/health",
      methods: [apigatewayv2.HttpMethod.GET],
      integration: new apigatewayv2Integrations.HttpLambdaIntegration(
        "HealthIntegration",
        apiHandler,
      ),
    });

    // CloudWatch Alarms (DLQ depth, API errors, Worker errors, stale data freshness)
    new cloudwatch.Alarm(this, "DlqDepthAlarm", {
      metric: this.ingestionDlq.metricApproximateNumberOfMessagesVisible(),
      threshold: 1,
      evaluationPeriods: 1,
      alarmDescription: "One or more ingestion messages landed in the DLQ.",
    });
    new cloudwatch.Alarm(this, "ApiErrorAlarm", {
      metric: apiHandler.metricErrors(),
      threshold: 5,
      evaluationPeriods: 2,
      alarmDescription: "API Lambda error spike.",
    });
    new cloudwatch.Alarm(this, "WorkerErrorAlarm", {
      metric: workerHandler.metricErrors(),
      threshold: 1,
      evaluationPeriods: 1,
      alarmDescription: "Worker Lambda failed processing ingestion batch.",
    });
    new cloudwatch.Alarm(this, "StaleDataFreshnessAlarm", {
      metric: new cloudwatch.Metric({
        namespace: "OpenMizan",
        metricName: "DataAgeHours",
        dimensionsMap: { Environment: props.envName },
        statistic: "Maximum",
        period: cdk.Duration.hours(1),
      }),
      threshold: 72,
      evaluationPeriods: 2,
      alarmDescription: "Published dataset freshness exceeded 72 hours.",
    });

    // AWS Budgets monthly cost cap notification
    new budgets.CfnBudget(this, "MonthlyBudget", {
      budget: {
        budgetName: `openmizan-${props.envName}-monthly`,
        budgetLimit: { amount: budgetUsd, unit: "USD" },
        budgetType: "COST",
        timeUnit: "MONTHLY",
      },
      notificationsWithSubscribers: [
        {
          notification: {
            comparisonOperator: "GREATER_THAN",
            notificationType: "ACTUAL",
            threshold: 80,
            thresholdType: "PERCENTAGE",
          },
          subscribers: [{ address: alertEmail, subscriptionType: "EMAIL" }],
        },
      ],
    });

    new cdk.CfnOutput(this, "CloudFrontDomain", { value: this.distribution.distributionDomainName });
    new cdk.CfnOutput(this, "ApiEndpoint", { value: this.httpApi.apiEndpoint });
    new cdk.CfnOutput(this, "IngestionQueueUrl", { value: this.ingestionQueue.queueUrl });
  }
}
