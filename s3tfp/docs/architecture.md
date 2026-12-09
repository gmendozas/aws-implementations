# Architecture

## Overview

The SAM template creates a private, versioned S3 bucket, a .NET 10 Lambda
function, a scoped execution role, a CloudWatch log group, and an S3
`ObjectCreated` notification filtered to the `incoming/` prefix.

```mermaid
flowchart LR
    U[Uploader] -->|PutObject incoming/key| B[S3 bucket]
    B -->|ObjectCreated: incoming/| L[Lambda Function]
    L -->|HeadObject exact source version| B
    L -->|If-None-Match: * PutObject processed/hash.json| B
    L -->|CreateLogStream / PutLogEvents| C[CloudWatch Logs]
    S[SAM template] -->|configures| B
    S -->|creates| L
    S -->|creates scoped role| R[IAM role]
    R -.->|GetObjectVersion incoming/*| B
    R -.->|PutObject processed/*| B
    R -.->|write function logs| C
```

## Processing flow

1. The bucket is versioned and sends all `ObjectCreated` events with keys
   starting `incoming/` to the Lambda function. The distinct `processed/`
   prefix is outside that filter.
2. The handler URL-decodes the S3 event key, checks that the event bucket
   matches the `BUCKET_NAME` environment variable, and rejects keys outside
   `incoming/`.
3. The processor calls `GetObjectMetadata` with the event's version ID. It
   captures the source bucket, key, version ID, content type, size, and ETag;
   it does not download the file content.
4. The output key is `processed/<sha256>.json`, where the digest is computed
   from the source bucket, key, and version ID. A conditional put with
   `If-None-Match: *` writes the JSON result only when no result exists.
   S3's precondition-failed response means the same object version was already
   processed, so the duplicate is logged and skipped. A later version gets a
   distinct result key.
5. Access-denied errors are logged and rethrown so the Lambda invocation
   remains a failure rather than appearing successful.

S3 event delivery is at least once. Conditional result creation makes the
business output idempotent per source version; Lambda may still invoke the
handler and read metadata again for a duplicate event.

## IAM scope

The function role grants only:

- `s3:GetObjectVersion` on `incoming/*`, required to read metadata for the
  exact version in an S3 event.
- `s3:PutObject` on `processed/*`, required to create result objects.
- `logs:CreateLogStream` and `logs:PutLogEvents` on this function's log group.

The role cannot list the bucket, read processed objects, write to incoming,
delete objects, or create other log groups. The bucket blocks public access
and uses default AES-256 server-side encryption.

## CloudFormation dependency order

The bucket name is provided as a parameter and reused in the function
environment and IAM resource ARNs. This avoids a dependency cycle between the
bucket notification, the Lambda permission, and the function. The bucket
notification depends on the Lambda invoke permission, which is scoped to the
bucket ARN and deployment account.
