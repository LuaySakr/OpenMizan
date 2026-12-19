import * as cdk from "aws-cdk-lib";
import * as apigatewayv2 from "aws-cdk-lib/aws-apigatewayv2";
import * as apigatewayv2Integrations from "aws-cdk-lib/aws-apigatewayv2-integrations";
import * as cloudfront from "aws-cdk-lib/aws-cloudfront";
import * as origins from "aws-cdk-lib/aws-cloudfront-origins";
import * as dynamodb from "aws-cdk-lib/aws-dynamodb";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as logs from "aws-cdk-lib/aws-logs";
import * as s3 from "aws-cdk-lib/aws-s3";
import { Construct } from "constructs";

export interface OpenMizanStackProps extends cdk.StackProps {
  envName: string;
}

export class OpenMizanStack extends cdk.Stack {
  public readonly staticBucket: s3.Bucket;
  public readonly evidenceBucket: s3.Bucket;
  public readonly metadataTable: dynamodb.Table;
  public readonly distribution: cloudfront.Distribution;
  public readonly httpApi: apigatewayv2.HttpApi;

  constructor(scope: Construct, id: string, props: OpenMizanStackProps) {
    super(scope, id, props);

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

    const apiLogGroup = new logs.LogGroup(this, "ApiLambdaLogs", {
      retention:
        props.envName === "prod" ? logs.RetentionDays.THREE_MONTHS : logs.RetentionDays.ONE_MONTH,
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

    this.httpApi = new apigatewayv2.HttpApi(this, "OpenMizanHttpApi", {
      apiName: `openmizan-api-${props.envName}`,
    });
    this.httpApi.addRoutes({
      path: "/health",
      methods: [apigatewayv2.HttpMethod.GET],
      integration: new apigatewayv2Integrations.HttpLambdaIntegration(
        "HealthIntegration",
        apiHandler,
      ),
    });

    new cdk.CfnOutput(this, "CloudFrontDomain", { value: this.distribution.distributionDomainName });
    new cdk.CfnOutput(this, "ApiEndpoint", { value: this.httpApi.apiEndpoint });
  }
}
