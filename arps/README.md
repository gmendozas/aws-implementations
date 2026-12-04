# Automated receipt processing system

This AWS SAM application processes uploaded receipts. An S3 object-created
event is routed through EventBridge and SQS to a Lambda function, which calls
Amazon Textract `AnalyzeExpense`, stores normalized expense fields in DynamoDB,
and sends an email summary with Amazon SES.

## Project documentation

- [Architecture](docs/architecture.md): event flow, resources, permissions,
  region fallback, limits, and retry behavior.
- [Code style](docs/code-style.md): Python and AWS SAM conventions.

## Requirements and limits

- AWS SAM CLI and AWS CLI credentials with permission to deploy the resources
  in `template.yaml`.
- Amazon Textract `AnalyzeExpense` supports JPEG, PNG, PDF, and TIFF. The
  supported lowercase suffixes are `.jpg`, `.jpeg`, `.png`, `.pdf`, `.tif`,
  and `.tiff`.
- This project uses synchronous Textract analysis: receipts are limited to
  10 MiB, and PDF/TIFF documents must be one page. Password-protected PDFs are
  not supported.
- The stack creates the configured SES sender identity. Verify it using the
  verification email from SES before sending. If the SES account is in its
  sandbox, the notification recipient must also be verified in the same AWS
  Region. SES sending limits and production access are account-specific.
- Textract calls use the deployment Region when it has a Textract endpoint.
  Otherwise, the configured `TextractFallbackRegion` is used (default:
  `us-east-1`). The Lambda sends document bytes rather than an S3 object
  reference so the fallback can process a receipt stored in a bucket in a
  different Region.

## Validate and deploy

Run these commands from this directory:

```sh
python3 -m unittest discover -s tests -v
sam validate --lint
sam build
sam deploy --guided
```

The standard-library unit tests can run without AWS credentials or third-party
test dependencies. `sam validate` and `sam build` require the AWS SAM CLI.
Deployment is optional and creates AWS resources.

During guided deployment, provide `SenderEmail` and `NotificationEmail`.
`TextractFallbackRegion` defaults to `us-east-1`. Deployment creates AWS
resources and requires credentials and permissions; do not run it as a local
test.

After deployment, use the `ReceiptBucketName` stack output to upload a
supported receipt:

```sh
aws s3 cp ./receipt.jpg s3://RECEIPT_BUCKET_NAME/receipts/receipt.jpg
```

The extracted data is stored in the table named by the `ReceiptTableName`
output. The `ReceiptProcessingDeadLetterQueueUrl` output identifies the queue for
receipts that exhaust Lambda processing retries. The
`ReceiptEventDeliveryDeadLetterQueueUrl` output identifies EventBridge
delivery failures. The source bucket is private; use authorized AWS
credentials to inspect or retrieve uploaded receipts.

## Processing behavior

- The DynamoDB record is keyed by the EventBridge event ID and stores the
  source bucket/key, processing time, Textract Region, normalized summary and
  line-item fields, and email notification status. Geometry and raw Textract
  blocks are omitted to keep records focused and compact.
- The email contains the receipt S3 URI and detected summary fields. The
  recipient is configured at deployment; extracted receipt details may be
  sensitive, so use an intended, access-controlled mailbox.
- EventBridge retries failed deliveries to the processing queue up to five
  times over one hour, then routes them to its delivery dead-letter queue. SQS
  retries Lambda processing failures up to five receives, then routes them to
  the processing dead-letter queue. Delivery is at-least-once; retries after an
  email succeeds but before the status update can produce a duplicate
  notification.
- Textract and SES usage may incur AWS charges.
