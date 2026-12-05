# Architecture

## Overview

CloudFormation creates a private, encrypted, versioned S3 bucket and a managed
IAM policy limited to uploading objects. The .NET console application reads a
local file and sends it to the bucket using the requested object key.

```mermaid
flowchart LR
    U[Local user] -->|file path, bucket, object key| A[S3Uploader .NET app]
    A -->|PutObject using AWS SDK credentials| S[Private S3 bucket]
    C[CloudFormation template] -->|creates| S
    C -->|creates upload-only policy| I[IAM managed policy]
    I -. attached to .-> P[Application AWS identity]
    P -. authorizes .-> A
```

## Components and behavior

1. The shared [`template.yaml`](../../template.yaml) creates an S3 bucket with
   all S3 Block Public Access settings enabled, server-side AES-256 encryption
   by default, and versioning enabled.
2. The template creates an IAM managed policy that allows `s3:PutObject` only
   for object ARNs in the created bucket. The policy is output by the stack and
   must be attached to the identity used by the application.
3. `Program.cs` accepts a local file path, bucket name, and object key. It
   resolves the AWS Region from `AWS_REGION` or `appsettings.json` and creates
   an AWS SDK S3 client using the standard credential chain.
4. `S3Service` validates the inputs and file, then calls `PutObjectAsync`.
   `UploadResult` returns the destination, ETag, and version ID from S3.
5. The program logs the successful destination or reports AWS and local input
   errors to standard error with a non-zero exit code.

The bucket's default encryption applies to uploaded objects without requiring
the application to manage encryption keys. Versioning preserves earlier
object versions when the same key is uploaded again.

## Security boundaries

- The bucket blocks public ACLs and public policies.
- Bucket-level default encryption and versioning are enabled.
- The application policy grants only `s3:PutObject` on this bucket's objects.
- The policy does not grant bucket listing, object reads, or object deletion.
- AWS credentials are supplied by the SDK credential chain and are not stored
  in application settings.
- The bucket is retained when the CloudFormation stack is deleted.

## Limits

The application sends a single S3 `PutObject` request. S3 supports objects up
to 5 GB for this operation. Multipart upload support for larger files is out
of scope.
