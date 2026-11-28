# Runbook: Efiling 503

## Symptom

The court e-filing service returns HTTP error 503 (Service Unavailable), and its subsequent retry attempts also fail.
- **error_type:** `UpstreamError`

## Likely cause

The temporary unavailability likely occurs because the service is experiencing heavy traffic or undergoing maintenance.

## Check

1. Retrieve logs related to e-filing service unavailability (HTTP 503 errors) from the last 10 minutes:

   aws logs filter-log-events \
     --log-group-name /ecs/stratacase \
     --filter-pattern '{ $.error_type = "UpstreamError" }' \
     --start-time $(($(date +%s) - 600))000 \
     --region ap-southeast-2
   
2. Identify the request_id and error_type from the retrieved logs.


3. Retrieve all log lines associated with the same request_id from the last 10 minutes, where REQUEST_ID refers to the request_id identified in Step 2:

    QUERY_ID=$(aws logs start-query \
      --log-group-name /ecs/stratacase \
      --query-string 'fields @timestamp, @message | filter request_id = "REQUEST_ID"' \
      --start-time $(($(date +%s) - 600)) \
      --end-time $(date +%s) \
      --region ap-southeast-2 \
      --query 'queryId' \
      --output text)

    aws logs get-query-results \
      --query-id "$QUERY_ID" \
      --region ap-southeast-2

4. Count how many times the same error_type occurred within the last 10 minutes:
    QUERY_ID=$(aws logs start-query \
      --log-group-name /ecs/stratacase \
      --query-string 'filter error_type = "UpstreamError" | stats count(*) as error_count' \
      --start-time $(($(date +%s) - 600)) \
      --end-time $(date +%s) \
      --region ap-southeast-2 \
      --query 'queryId' \
      --output text)

    aws logs get-query-results \
      --query-id "$QUERY_ID" \
      --region ap-southeast-2

## Fix

1. Optimise the existing retry mechanism so that the service can automatically recover from HTTP Error 503.
2. Gradually increase the e-filing service's request rate.

## Severity

P1 – E-filing service unavailability (HTTP Error 503) can prevent clients from successfully performing necessary filing actions, potentially causing them to miss filing deadlines.
