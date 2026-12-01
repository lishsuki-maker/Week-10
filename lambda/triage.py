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
        queryString=(
            f'fields @timestamp, @message '
            f'| filter request_id = "{request_id}"'
        )
    )

    count_query_response = logs.start_query(
        logGroupName=LOG_GROUP,
        startTime=start,
        endTime=end,
        queryString=(
            f'filter error_type = "{error_type}" '
            f'| stats count(*) as error_count'
        )
    )

    query_id = query_response["queryId"]

    while True:
        log_response = logs.get_query_results(queryId=query_id)

        if log_response["status"] == "Complete":
            log_lines = log_response["results"]
            break

        if log_response["status"] in ["Failed", "Cancelled", "Timeout"]:
            raise RuntimeError(
                f"CloudWatch log query failed: {log_response['status']}"
            )

        time.sleep(1)

    count_query_id = count_query_response["queryId"]

    while True:
        count_log_response = logs.get_query_results(
            queryId=count_query_id
        )

        if count_log_response["status"] == "Complete":
            count_log_lines = count_log_response["results"]
            break

        if count_log_response["status"] in ["Failed", "Cancelled", "Timeout"]:
            raise RuntimeError(
                f"CloudWatch count query failed: "
                f"{count_log_response['status']}"
            )

        time.sleep(1)

    error_count = 0

    if count_log_lines:
        error_count = int(count_log_lines[0][0]["value"])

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
Analyse the identified error using ONLY the supplied log context
and the three retrieved runbook results.

Error type: {error_type}
Error message: {error_message}

Log context:
{json.dumps(log_context)}

Runbook results:
{json.dumps(runbooks)}

Return ONLY a valid JSON object using exactly this structure.

For severity, choose P1, P2 or P3.
For category, choose database, config, dependency,
infrastructure or unknown.
For runbook, return the file path of the single most relevant
runbook used, or null if none is relevant.
For confidence, choose high, medium or low. If runbook is null, confidence MUST be low.
For occurrences_last_10_min, use the supplied error_count exactly.

{{
    "severity": "P1",
    "category": "database",
    "root_cause": "One or two sentences explaining the likely cause.",
    "suggested_fix": ["step 1", "step 2"],
    "runbook": null,
    "confidence": "medium",
    "occurrences_last_10_min": {error_count}
}}
"""
                    }
                ]
            }
        ]
    )

    content_blocks = model_response["output"]["message"]["content"]

    print("Bedrock stop reason:", model_response.get("stopReason"))
    print("Bedrock content blocks:", json.dumps(content_blocks))

    text_blocks = [
        block["text"]
        for block in content_blocks
        if "text" in block
    ]

    if not text_blocks or not text_blocks[0].strip():
        raise ValueError("Claude returned an empty text response")

    response_text = text_blocks[0].strip()

    if response_text.startswith("```"):
        response_text = response_text.replace("```json", "", 1)
        response_text = response_text.replace("```", "").strip()

    try:
        triage_json = json.loads(response_text)

    except json.JSONDecodeError:
        print("Invalid Claude JSON response:", repr(response_text))
        raise

    required_fields = [
        "severity",
        "category",
        "root_cause",
        "suggested_fix",
        "runbook",
        "confidence",
        "occurrences_last_10_min"
    ]

    missing_fields = [
        field for field in required_fields
        if field not in triage_json
    ]

    if missing_fields:
        raise ValueError(
            f"Claude response is missing fields: {missing_fields}"
        )

    if error_type == "OSError":
        triage_json["runbook"] = None
        triage_json["confidence"] = "low"

    elif triage_json["runbook"] is None:
        triage_json["confidence"] = "low"

    return triage_json

def publish_triage_json(triage_json, error_type):
    message_subject = (
        f"[{triage_json['severity']}] StrataCase "
        f"{error_type} - AI triage"
    )

    response = sns.publish(
        TopicArn=TOPIC_ARN,
        Subject=message_subject,
        Message=json.dumps(triage_json, indent=2)
    )

    print("SNS notification published:", response["MessageId"])


def log_triage_json(triage_json):
    print("Final triage result:")
    print(json.dumps(triage_json, indent=2))


def handler(event, context):
    payload = decode_log_event(event)

    for log_event in payload["logEvents"]:
        log_data = json.loads(log_event["message"])

        request_id = log_data["request_id"]
        error_type = log_data["error_type"]
        error_message = log_data["message"]

        print("Processing error:", error_type)
        print("Request ID:", request_id)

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
