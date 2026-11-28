# Runbook: Missing Secret

## Symptom

When a client signs a cost agreement, the portal generates the following error:
- **error_type:** `ConfigError`
- **message:** `ESIGN_API_KEY is not set`

## Likely cause

The error likely occurs because ESIGN_API_KEY cannot be retrieved.

## Check

1. Review the ECS Task Definition to verify whether ESIGN_API_KEY has been configured.

   TASK_DEFINITION=$(aws ecs describe-services \
       --cluster edrina-stratacase-ecs-cluster \
       --services edrina-stratacase-ecs-service \
       --region ap-southeast-2 \
       --query 'services[0].taskDefinition' \
       --output text)

   aws ecs describe-task-definition \
       --task-definition "$TASK_DEFINITION" \
       --region ap-southeast-2 \
       --query 'taskDefinition.{executionRoleArn:executionRoleArn,containerDefinitions:containerDefinitions}'

2. Retrieve the metadata of the referenced ESIGN_API_KEY secret to verify that it exists in AWS Secrets Manager, where SECRET_ARN refers to the ARN identified in Step 1.

    aws secretsmanager describe-secret \
        --secret-id <secret-ARN> \
        --region ap-southeast-2

3. Verify whether the ECS Task Execution Role has permission to retrieve the secret from AWS Secrets Manager, where TASK_EXECUTION_ROLE_ARN and SECRET_ARN refer to the ARNs identified in Step 1. 

    aws iam simulate-principal-policy \
      --policy-source-arn <task-execution-role-ARN> \
      --action-names secretsmanager:GetSecretValue \
      --resource-arns <secret-ARN>
      --region ap-southeast-2

## Fix

1. If an e-signing API key does not already exist, generate one. 
2. Ensure that the e-signing API key is stored in AWS Secrets Manager and set as an environment variable in the ECS container, if this has not already been configured. If any of these changes are made to the existing configuration, register a new Task Definition revision and update the ECS service to use the new revision.
3. Ensure that the ECS Task Execution Role has the permissions required to retrieve the stored key.

## Severity

P2 – Missing secrets can prevent clients from signing cost agreements as evidence of their receipt and acceptance.
