import * as cdk from "aws-cdk-lib";
import { Match, Template } from "aws-cdk-lib/assertions";
import { describe, expect, it } from "vitest";
import { OpenMizanStack } from "../lib/openmizan-stack";

describe("OpenMizanStack baseline serverless security", () => {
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

  it("uses on-demand DynamoDB with PITR and bounded Python 3.12 Lambda", () => {
    template.hasResourceProperties("AWS::DynamoDB::Table", {
      BillingMode: "PAY_PER_REQUEST",
      PointInTimeRecoverySpecification: { PointInTimeRecoveryEnabled: true },
    });
    template.hasResourceProperties("AWS::Lambda::Function", {
      Runtime: "python3.12",
      ReservedConcurrentExecutions: Match.anyValue(),
    });
  });
});
