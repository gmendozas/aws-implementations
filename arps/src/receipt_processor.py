import json
import logging
import os
from datetime import datetime, timezone
from decimal import Decimal

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

session = boto3.session.Session()
deployment_region = session.region_name
available_textract_regions = set(session.get_available_regions("textract"))
fallback_region = os.environ.get("TEXTRACT_FALLBACK_REGION", "us-east-1")


def _resolve_textract_region(deployment_region, available_regions, fallback_region):
    if deployment_region in available_regions:
        return deployment_region
    if fallback_region in available_regions:
        return fallback_region
    raise RuntimeError(
        "Textract is unavailable in deployment region "
        f"{deployment_region!r} and fallback region {fallback_region!r}."
    )


textract_region = _resolve_textract_region(
    deployment_region, available_textract_regions, fallback_region
)
if textract_region != deployment_region:
    logger.warning(
        "Textract is unavailable in deployment region %s; using %s.",
        deployment_region,
        textract_region,
    )

s3 = boto3.client("s3")
textract = session.client("textract", region_name=textract_region)
dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(os.environ["RECEIPT_TABLE"])
ses = boto3.client("ses")

SENDER_EMAIL = os.environ["SENDER_EMAIL"]
NOTIFICATION_EMAIL = os.environ["NOTIFICATION_EMAIL"]
MAX_RECEIPT_BYTES = int(os.environ.get("MAX_RECEIPT_BYTES", "10485760"))
SUPPORTED_SUFFIXES = (".jpg", ".jpeg", ".png", ".pdf", ".tif", ".tiff")


def _normalize_field(field):
    normalized = {}
    field_type = (field.get("Type") or {}).get("Text")
    label = (field.get("LabelDetection") or {}).get("Text")
    value_detection = field.get("ValueDetection") or {}
    value = value_detection.get("Text")
    confidence = value_detection.get("Confidence")
    currency_code = (field.get("Currency") or {}).get("Code")

    if field_type:
        normalized["type"] = field_type
    if label:
        normalized["label"] = label
    if value is not None:
        normalized["value"] = value
    if confidence is not None:
        normalized["confidence"] = Decimal(str(confidence))
    if currency_code:
        normalized["currency_code"] = currency_code
    return normalized


def _normalize_expense_documents(response):
    documents = []
    for expense_document in response.get("ExpenseDocuments", []):
        document = {
            "summary_fields": [
                _normalize_field(field)
                for field in expense_document.get("SummaryFields", [])
            ],
            "line_item_groups": [],
        }
        if "ExpenseIndex" in expense_document:
            document["expense_index"] = expense_document["ExpenseIndex"]

        for group in expense_document.get("LineItemGroups", []):
            normalized_group = {
                "line_items": [
                    [
                        _normalize_field(field)
                        for field in line_item.get("LineItemExpenseFields", [])
                    ]
                    for line_item in group.get("LineItems", [])
                ]
            }
            if "LineItemGroupIndex" in group:
                normalized_group["group_index"] = group["LineItemGroupIndex"]
            document["line_item_groups"].append(normalized_group)
        documents.append(document)
    return documents


def _notification_body(bucket, key, expense_documents):
    lines = [
        "A receipt has been processed.",
        "",
        f"Source: s3://{bucket}/{key}",
    ]
    for document_number, document in enumerate(expense_documents, start=1):
        lines.extend(["", f"Extracted fields (document {document_number}):"])
        if not document["summary_fields"]:
            lines.append("- No summary fields were detected.")
        for field in document["summary_fields"]:
            label = field.get("label") or field.get("type") or "Field"
            value = field.get("value", "(not detected)")
            lines.append(f"- {label}: {value}")

        line_items = [
            item
            for group in document["line_item_groups"]
            for item in group["line_items"]
        ]
        if line_items:
            lines.append(f"Line items detected: {len(line_items)}")
    if not expense_documents:
        lines.extend(["", "Textract did not return any expense documents."])
    return "\n".join(lines)


def _process_receipt(event):
    detail = event["detail"]
    bucket = detail["bucket"]["name"]
    key = detail["object"]["key"]
    receipt_id = event["id"]

    if not key.lower().endswith(SUPPORTED_SUFFIXES):
        raise ValueError(f"Unsupported receipt file type: {key!r}")

    receipt_object = s3.get_object(Bucket=bucket, Key=key)
    body = receipt_object["Body"]
    try:
        content_length = receipt_object.get("ContentLength")
        if content_length is not None and content_length > MAX_RECEIPT_BYTES:
            raise ValueError(
                f"Receipt is {content_length} bytes; the limit is "
                f"{MAX_RECEIPT_BYTES} bytes."
            )
        receipt_bytes = body.read(MAX_RECEIPT_BYTES + 1)
    finally:
        body.close()

    if not receipt_bytes:
        raise ValueError(f"Receipt is empty: s3://{bucket}/{key}")
    if len(receipt_bytes) > MAX_RECEIPT_BYTES:
        raise ValueError(f"Receipt exceeds the {MAX_RECEIPT_BYTES}-byte limit.")

    textract_response = textract.analyze_expense(
        Document={"Bytes": receipt_bytes}
    )
    expense_documents = _normalize_expense_documents(textract_response)
    processed_at = datetime.now(timezone.utc).isoformat()
    item = {
        "receipt_id": receipt_id,
        "source_bucket": bucket,
        "source_key": key,
        "processed_at": processed_at,
        "textract_region": textract_region,
        "expense_documents": expense_documents,
        "notification_status": "PENDING",
    }
    if event.get("time"):
        item["uploaded_at"] = event["time"]
    table.put_item(Item=item)

    ses.send_email(
        Source=SENDER_EMAIL,
        Destination={"ToAddresses": [NOTIFICATION_EMAIL]},
        Message={
            "Subject": {
                "Data": "Receipt processing complete",
                "Charset": "UTF-8",
            },
            "Body": {
                "Text": {
                    "Data": _notification_body(bucket, key, expense_documents),
                    "Charset": "UTF-8",
                }
            },
        },
    )

    table.update_item(
        Key={"receipt_id": receipt_id},
        UpdateExpression=(
            "SET notification_status = :status, "
            "notification_sent_at = :sent_at"
        ),
        ExpressionAttributeValues={
            ":status": "SENT",
            ":sent_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    logger.info(
        "Processed receipt receipt_id=%s textract_region=%s",
        receipt_id,
        textract_region,
    )
    return {
        "receipt_id": receipt_id,
        "notification_status": "SENT",
        "textract_region": textract_region,
    }


def handler(event, context):
    batch_item_failures = []
    for record in event["Records"]:
        message_id = record["messageId"]
        try:
            eventbridge_event = json.loads(record["body"])
            _process_receipt(eventbridge_event)
        except Exception:
            logger.exception("Failed to process SQS message %s", message_id)
            batch_item_failures.append({"itemIdentifier": message_id})
    return {"batchItemFailures": batch_item_failures}
