import base64
import gzip
import json
import os
import time

import boto3

LOG_GROUP = os.environ["LOG_GROUP"]
KNOWLEDGE_BASE_ID = os.environ["KNOWLEDGE_BASE_ID"]
MODEL_ID = os.environ["MODEL_ID"]
TOPIC_ARN = os.environ["SNS_TOPIC_ARN"]

logs = boto3.client("logs")
bedrock_agent = boto3.client("bedrock-agent-runtime")
bedrock = boto3.client("bedrock-runtime")
sns = boto3.client("sns")

def decode_log_event(event):
    compressed_data = base64.b64decode(event["awslogs"]["data"])
    uncompressed_data = gzip.decompress(compressed_data)
    payload = json.loads(uncompressed_data)

    return payload

def get_log_context(request_id, error_type):
    start = int(time.time()) - 600
    end = int(time.time())

    query_response = logs.start_query(
        logGroupName=LOG_GROUP,
        startTime=start,
        endTime=end,
        queryString=f'fields @timestamp, @message | filter request_id = "{request_id}"'
    )

    count_query_response = logs.start_query(
        logGroupName=LOG_GROUP,
        startTime=start,
        endTime=end,
        queryString=f'filter error_type = "{error_type}" | stats count(*) as error_count'
    )

    query_id = query_response["queryId"]
    
    while True:
        log_response = logs.get_query_results(queryId=query_id)

        if log_response["status"] == "Complete":
            log_lines = log_response["results"]
            break

        time.sleep(1)


    count_query_id = count_query_response["queryId"]
    
    while True:
        count_log_response = logs.get_query_results(queryId=count_query_id)

        if count_log_response["status"] == "Complete":
            count_log_lines = count_log_response["results"]
            break

        time.sleep(1)
    
    error_count = 0

    if count_log_lines:
        error_count = int(count_logs_lines[0][0]["value"])

    return {
        "log_lines_with_same_request_id": log_lines,
        "error_count_of_same_error_type": error_count
    }

def retrieve_runbooks(error_message):
    retrieval_response = bedrock_agent.retrieve(
        knowledgeBaseId=KNOWLEDGE_BASE_ID,
        retrievalQuery={
            "text": error_message
        },
        retrievalConfiguration={
            "vectorSearchConfiguration": {
                "numberOfResults": 3
            }
        }
    )

    return retrieval_response["retrievalResults"]

def ask_model(error_type, error_message, log_context, runbooks, error_count):
    model_response = bedrock.converse(
        modelId=MODEL_ID,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "text": f"""
Analyse the identified error using ONLY the supplied log context and the three retrieved runbook results.

Error type: {error_type}
Error message: {error_message}

Log context:
{json.dumps(log_context)}

Runbook results:
{json.dumps(runbooks)}

Return the results using exactly the following JSON structure.
For severity, category and confidence, select exactly one value from the options provided.
For runbook, return the file path of the single most relevant runbook used in the analysis, or null if none is relevant.
For occurrences_last_10_min, use the supplied error_count exactly.

{{
    "severity": "P1 | P2 | P3",
    "category": "database | config | dependency | infrastructure | unknown",
    "root_cause": "one or two sentences",
    "suggested_fix": ["step 1", "step 2"],
    "runbook": "matching runbook file path or null",
    "confidence": "high | medium | low",
    "occurrences_last_10_min": {error_count}
}}
"""
                    }
                ]
            }
        ]
    )

    triage_json = json.loads(
        model_response["output"]["message"]["content"][0]["text"]
    )

    return triage_json


def publish_triage_json(triage_json, error_type):
    message_subject = (
        f"[{triage_json['severity']}] StrataCase {error_type} - AI triage"
    )

    sns.publish(
        TopicArn=TOPIC_ARN,
        Subject=message_subject,
        Message=json.dumps(triage_json)
    )


def log_triage_json(triage_json):
    print(json.dumps(triage_json))


def handler(event, context):
    payload = decode_log_event(event)

    for log_event in payload["logEvents"]:
        log_data = json.loads(log_event["message"])

        request_id = log_data["request_id"]
        error_type = log_data["error_type"]
        error_message = log_data["message"]

        log_context = get_log_context(request_id, error_type)
        error_count = log_context["error_count_of_same_error_type"]

        runbooks = retrieve_runbooks(error_message)

        triage_json = ask_model(
            error_type,
            error_message,
            log_context,
            runbooks,
            error_count
        )

        publish_triage_json(triage_json, error_type)

        log_triage_json(triage_json)
