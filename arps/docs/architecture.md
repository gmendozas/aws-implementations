# Architecture

## Overview

The application extracts expense data from receipt uploads and notifies a
configured recipient:

```mermaid
flowchart LR
    U[User uploads receipt] --> S[Private encrypted S3 bucket]
    S -->|Object Created| E[EventBridge rule]
    E -->|Matching upload| Q[Receipt processing SQS queue]
    Q -->|Event source mapping| L[Receipt processor Lambda]
    E -. delivery failure .-> ED[SQS event-delivery DLQ]
    Q -. after five receives .-> PD[SQS processing DLQ]
    L -->|Read bytes| S
    L -->|AnalyzeExpense| T[Amazon Textract]
    L -->|Normalized fields and status| D[(DynamoDB receipt table)]
    L -->|Email summary| M[Amazon SES]
    M --> R[Configured recipient]
```

## Components and flow

1. `ReceiptBucket` emits object-created events to EventBridge.
2. `ReceiptUploadRule` matches supported lowercase file suffixes and sends
   matching events to `ReceiptProcessingQueue`.
3. The SQS event source mapping invokes `ReceiptProcessorFunction` with one
   message per batch. The Lambda checks the suffix and 10 MiB input limit, then
   reads the object bytes from S3.
4. The Lambda uses Textract `AnalyzeExpense` to extract receipt summary fields
   and line items. It selects the deployment Region if Textract is available there;
   otherwise, it uses the configured fallback Region (default `us-east-1`).
5. The Lambda normalizes Textract's expense fields, writes them to
   `ReceiptTable`, sends a plain-text summary through SES, and updates the
   record's notification status.
6. EventBridge retries delivery to the processing queue up to five times within
   one hour. Delivery failures go to `ReceiptEventDeliveryDeadLetterQueue`.
   SQS retries Lambda processing failures up to five receives before moving
   them to `ReceiptProcessingDeadLetterQueue`.

The Lambda passes document bytes to Textract rather than an S3 object
reference. Textract requires the S3 bucket and Textract endpoint to be in the
same Region when an S3 reference is used; passing bytes allows the fallback
endpoint to analyze an object in the deployment Region.

## Data and limits

- Synchronous Textract `AnalyzeExpense` supports JPEG, PNG, PDF, and TIFF
  documents up to 10 MiB. PDF and TIFF input must be one page. Password-
  protected PDFs are unsupported.
- The event rule accepts `.jpg`, `.jpeg`, `.png`, `.pdf`, `.tif`, and `.tiff`
  suffixes in lowercase.
- The SQS processing queue uses a 720-second visibility timeout, six times
  the Lambda's 120-second timeout, and retains messages for four days.
- DynamoDB items are keyed by EventBridge event ID. Stored data includes
  normalized summary fields and line-item groups, but not raw Textract blocks
  or geometry.
- EventBridge and SQS delivery is at-least-once. A retry after SES sends
  successfully but before DynamoDB records the sent status can result in a
  duplicate email.
- SES identity verification, sandbox restrictions, and sending quotas apply in
  the deployment Region.

## Security boundaries

- The receipt bucket blocks public access and uses S3-managed encryption.
- The Lambda can read only from the receipt bucket, write/update only the
  receipt table, send only the Textract `AnalyzeExpense` operation, and send
  email using the configured SES sender identity.
- The EventBridge rule is allowed to send events only to the processing queue
  and event-delivery dead-letter queue. The Lambda role can poll only the
  processing queue.
- Receipt data and summaries may contain sensitive personal or financial
  information. Restrict access to the bucket, table, queue, and recipient
  mailbox.

## Deployment

`template.yaml` defines the resources, environment variables, permissions,
event filters, SQS event source mapping, and retry policies. Run
`sam validate --lint` and `sam build` from the project directory. Deploy only
when AWS deployment is explicitly intended: `sam deploy --guided`.
