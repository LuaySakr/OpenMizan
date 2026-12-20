import * as cdk from "aws-cdk-lib";
import { Match, Template } from "aws-cdk-lib/assertions";
import { describe, expect, it } from "vitest";
import { OidcDeployStack } from "../lib/oidc-deploy-stack";
import { OpenMizanStack } from "../lib/openmizan-stack";

describe("OpenMizanStack full serverless security & operations", () => {
  const app = new cdk.App();
  const stack = new OpenMizanStack(app, "TestOpenMizan", { envName: "dev" });
  const template = Template.fromStack(stack);

  it("blocks public access on both S3 buckets and retains evidence", () => {
    template.resourceCountIs("AWS::S3::Bucket", 2);
    const buckets = template.findResources("AWS::S3::Bucket");
    for (const resource of Object.values(buckets)) {
      expect(resource.DeletionPolicy).toBe("Retain");
      expect(resource.Properties.PublicAccessBlockConfiguration).toEqual({
        BlockPublicAcls: true,
        BlockPublicPolicy: true,
        IgnorePublicAcls: true,
        RestrictPublicBuckets: true,
      });
    }
  });

  it("uses CloudFront OAC and zero NAT gateways", () => {
    template.resourceCountIs("AWS::CloudFront::OriginAccessControl", 1);
    template.resourceCountIs("AWS::EC2::NatGateway", 0);
  });

  it("uses on-demand DynamoDB with PITR, SQS+DLQ, EventBridge, throttling, alarms & budget", () => {
    template.hasResourceProperties("AWS::DynamoDB::Table", {
      BillingMode: "PAY_PER_REQUEST",
      PointInTimeRecoverySpecification: { PointInTimeRecoveryEnabled: true },
    });
    template.resourceCountIs("AWS::SQS::Queue", 2);
    template.resourceCountIs("AWS::Events::Rule", 1);
    template.resourceCountIs("AWS::CloudWatch::Alarm", 4);
    template.resourceCountIs("AWS::Budgets::Budget", 1);
    template.hasResourceProperties("AWS::ApiGatewayV2::Stage", {
      DefaultRouteSettings: Match.objectLike({ ThrottlingRateLimit: 10 }),
    });
    template.hasResourceProperties("AWS::Lambda::Function", {
      Runtime: "python3.12",
      Handler: "api_entrypoint.handler",
      ReservedConcurrentExecutions: 10,
    });
    template.hasResourceProperties("AWS::Lambda::Function", {
      Runtime: "python3.12",
      Handler: "worker_entrypoint.handler",
      ReservedConcurrentExecutions: 5,
    });
    template.hasResourceProperties("AWS::ApiGatewayV2::Api", {
      CorsConfiguration: Match.objectLike({
        AllowMethods: Match.arrayWith(["GET", "POST", "OPTIONS"]),
      }),
    });
    template.resourceCountIs("AWS::ApiGatewayV2::Route", 10);
  });

  it("scopes GitHub OIDC deploy role strictly to repository environment", () => {
    const oidcApp = new cdk.App();
    const oidc = new OidcDeployStack(oidcApp, "TestOidc", {
      envName: "prod",
      githubOrg: "LuaySakr",
      githubRepo: "OpenMizan",
    });
    const t = Template.fromStack(oidc);
    t.hasResourceProperties("AWS::IAM::Role", {
      AssumeRolePolicyDocument: Match.objectLike({
        Statement: Match.arrayWith([
          Match.objectLike({
            Condition: Match.objectLike({
              StringEquals: Match.objectLike({
                "token.actions.githubusercontent.com:sub":
                  "repo:LuaySakr/OpenMizan:environment:prod",
              }),
            }),
          }),
        ]),
      }),
    });
  });
});
