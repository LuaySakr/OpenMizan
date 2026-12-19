import * as cdk from "aws-cdk-lib";
import { OpenMizanStack } from "../lib/openmizan-stack";

const app = new cdk.App();
const envName = (app.node.tryGetContext("env") as string | undefined) ?? "dev";

new OpenMizanStack(app, `OpenMizan-${envName}`, {
  envName,
  env: {
    account: process.env.CDK_DEFAULT_ACCOUNT ?? "000000000000",
    region: process.env.CDK_DEFAULT_REGION ?? "us-east-1",
  },
});
