import importlib
import json
import os
import sys
import types
import unittest
from decimal import Decimal
from unittest.mock import patch


class FakeBody:
    def __init__(self, content):
        self.content = content
        self.closed = False

    def read(self, amount=None):
        return self.content if amount is None else self.content[:amount]

    def close(self):
        self.closed = True


class FakeS3:
    def __init__(self):
        self.content = b"receipt image"
        self.content_length = len(self.content)
        self.requested = []
        self.last_body = None

    def get_object(self, *, Bucket, Key):
        self.requested.append((Bucket, Key))
        self.last_body = FakeBody(self.content)
        return {
            "ContentLength": self.content_length,
            "Body": self.last_body,
        }


class FakeTextract:
    def __init__(self):
        self.documents = []
        self.response = {
            "ExpenseDocuments": [
                {
                    "ExpenseIndex": 1,
                    "SummaryFields": [
                        {
                            "Type": {"Text": "VENDOR_NAME"},
                            "ValueDetection": {
                                "Text": "Corner Market",
                                "Confidence": 98.5,
                            },
                        },
                        {
                            "Type": {"Text": "TOTAL"},
                            "ValueDetection": {
                                "Text": "$12.40",
                                "Confidence": 97.0,
                            },
                            "Currency": {"Code": "USD"},
                        },
                    ],
                    "LineItemGroups": [
                        {
                            "LineItemGroupIndex": 1,
                            "LineItems": [
                                {
                                    "LineItemExpenseFields": [
                                        {
                                            "Type": {"Text": "ITEM"},
                                            "ValueDetection": {
                                                "Text": "Apples",
                                                "Confidence": 90.0,
                                            },
                                        }
                                    ]
                                }
                            ],
                        }
                    ],
                }
            ]
        }

    def analyze_expense(self, *, Document):
        self.documents.append(Document)
        return self.response


class FakeTable:
    def __init__(self):
        self.items = {}

    def put_item(self, *, Item):
        self.items[Item["receipt_id"]] = Item

    def update_item(
        self, *, Key, ExpressionAttributeValues, UpdateExpression
    ):
        item = self.items[Key["receipt_id"]]
        item["notification_status"] = ExpressionAttributeValues[":status"]
        item["notification_sent_at"] = ExpressionAttributeValues[":sent_at"]


class FakeSes:
    def __init__(self):
        self.messages = []

    def send_email(self, **kwargs):
        self.messages.append(kwargs)


class FakeSession:
    region_name = "ap-south-3"

    def __init__(self, textract_client):
        self.textract_client = textract_client

    def get_available_regions(self, service_name):
        return ["us-east-1"]

    def client(self, service_name, *, region_name):
        if service_name == "textract":
            self.textract_region = region_name
            return self.textract_client
        raise AssertionError(f"Unexpected session client: {service_name}")


def load_receipt_processor():
    fake_s3 = FakeS3()
    fake_textract = FakeTextract()
    fake_table = FakeTable()
    fake_ses = FakeSes()
    fake_session = FakeSession(fake_textract)
    fake_boto3 = types.ModuleType("boto3")
    fake_boto3.client = lambda service: {
        "s3": fake_s3,
        "ses": fake_ses,
    }[service]
    fake_boto3.resource = lambda service: types.SimpleNamespace(
        Table=lambda name: fake_table
    )
    fake_boto3.session = types.SimpleNamespace(Session=lambda: fake_session)

    with patch.dict(
        sys.modules,
        {"boto3": fake_boto3},
    ), patch.dict(
        os.environ,
        {
            "RECEIPT_TABLE": "test-receipts",
            "SENDER_EMAIL": "sender@example.com",
            "NOTIFICATION_EMAIL": "recipient@example.com",
            "TEXTRACT_FALLBACK_REGION": "us-east-1",
        },
    ):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
        try:
            module = importlib.import_module("receipt_processor")
        finally:
            sys.path.pop(0)
    module.s3 = fake_s3
    module.textract = fake_textract
    module.table = fake_table
    module.ses = fake_ses
    return module, fake_session, fake_s3, fake_textract, fake_table, fake_ses


receipt_processor, fake_session, fake_s3, fake_textract, fake_table, fake_ses = (
    load_receipt_processor()
)


class ReceiptProcessorTests(unittest.TestCase):
    def setUp(self):
        fake_s3.content = b"receipt image"
        fake_s3.content_length = len(fake_s3.content)
        fake_s3.requested.clear()
        fake_textract.documents.clear()
        fake_table.items.clear()
        fake_ses.messages.clear()

    def event(self, *, key="receipts/receipt.pdf"):
        return {
            "id": "event-123",
            "time": "2026-01-01T12:00:00Z",
            "detail": {
                "bucket": {"name": "receipt-bucket"},
                "object": {"key": key},
            },
        }

    def invoke(self, event):
        return receipt_processor.handler(
            {
                "Records": [
                    {
                        "messageId": "sqs-message-123",
                        "body": json.dumps(event),
                    }
                ]
            },
            None,
        )

    def test_prefers_deployment_region_when_textract_is_available(self):
        region = receipt_processor._resolve_textract_region(
            "ap-south-1", {"ap-south-1", "us-east-1"}, "us-east-1"
        )

        self.assertEqual(region, "ap-south-1")

    def test_errors_when_no_textract_region_is_available(self):
        with self.assertRaisesRegex(RuntimeError, "Textract is unavailable"):
            receipt_processor._resolve_textract_region(
                "ap-south-3", set(), "us-east-1"
            )

    def test_uses_textract_fallback_and_persists_and_emails_summary(self):
        self.assertEqual(fake_session.textract_region, "us-east-1")

        result = self.invoke(self.event())

        self.assertEqual(result["batchItemFailures"], [])
        self.assertEqual(
            fake_textract.documents, [{"Bytes": b"receipt image"}]
        )
        item = fake_table.items["event-123"]
        self.assertEqual(item["textract_region"], "us-east-1")
        self.assertEqual(item["notification_status"], "SENT")
        fields = item["expense_documents"][0]["summary_fields"]
        self.assertEqual(fields[0]["value"], "Corner Market")
        self.assertEqual(fields[0]["confidence"], Decimal("98.5"))
        self.assertEqual(fields[1]["currency_code"], "USD")
        self.assertEqual(
            len(item["expense_documents"][0]["line_item_groups"][0]["line_items"]),
            1,
        )
        self.assertEqual(len(fake_ses.messages), 1)
        email_body = fake_ses.messages[0]["Message"]["Body"]["Text"]["Data"]
        self.assertIn("Corner Market", email_body)
        self.assertIn("$12.40", email_body)

    def test_rejects_receipts_over_textract_size_limit(self):
        fake_s3.content_length = receipt_processor.MAX_RECEIPT_BYTES + 1

        result = self.invoke(self.event())

        self.assertEqual(
            result["batchItemFailures"],
            [{"itemIdentifier": "sqs-message-123"}],
        )
        self.assertEqual(fake_textract.documents, [])
        self.assertEqual(fake_table.items, {})
        self.assertEqual(fake_ses.messages, [])
        self.assertTrue(fake_s3.last_body.closed)

    def test_rejects_unsupported_receipt_suffix(self):
        result = self.invoke(self.event(key="receipts/receipt.csv"))

        self.assertEqual(
            result["batchItemFailures"],
            [{"itemIdentifier": "sqs-message-123"}],
        )
        self.assertEqual(fake_s3.requested, [])

    def test_ses_failure_returns_message_for_sqs_retry(self):
        with patch.object(
            fake_ses, "send_email", side_effect=RuntimeError("SES unavailable")
        ):
            result = self.invoke(self.event())

        self.assertEqual(
            result["batchItemFailures"],
            [{"itemIdentifier": "sqs-message-123"}],
        )
        self.assertEqual(
            fake_table.items["event-123"]["notification_status"], "PENDING"
        )


if __name__ == "__main__":
    unittest.main()
