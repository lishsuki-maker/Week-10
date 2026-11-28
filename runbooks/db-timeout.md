# Runbook: Database Timeout

## Symptom

When a database timeout occurs, /matters/<id> cannot be loaded, and the portal generates the following error:
- **error_type:** `DBTimeout`
- **message:** `connection to db timed out after 5s`

## Likely cause

A database timeout likely occurs because the initial connection to the database server reaches the configured timeout period.

## Check

1. Retrieve logs related to database timeouts from the last 10 minutes:

   aws logs filter-log-events \
     --log-group-name /ecs/stratacase \
     --filter-pattern '{ $.error_type = "DBTimeout" }' \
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
     --query-string 'filter error_type = "DBTimeout" | stats count(*) as error_count' \
     --start-time $(($(date +%s) - 600)) \
     --end-time $(date +%s) \
     --region ap-southeast-2 \
     --query 'queryId' \
     --output text)

   aws logs get-query-results \
     --query-id "$QUERY_ID" \
     --region ap-southeast-2
   
## Fix

1. Temporarily increase the relevant database connection timeout parameter.
2. Check whether the database connection succeeds. If it does, investigate and resolve any underlying network issues.
3. Once the issue is resolved, revert the connection timeout parameter to its original value if the temporary increase is no longer required.

## Severity

P2 -  Database timeouts can prevent clients from retrieving details about their court matters. 
