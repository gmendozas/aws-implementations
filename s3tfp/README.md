# S3 file processor

This .NET 10 AWS Lambda example handles S3 object-created events under
`incoming/`, reads the source object's metadata, and writes a JSON processing
result under `processed/`. The prefixes are separate so writing results cannot
trigger the function again.

The bucket is versioned. Results are named from a SHA-256 digest of the source
bucket, key, and version ID. Writes use S3's `If-None-Match: *` condition, so
duplicate deliveries for the same object version do not create a second
business result. A new version of an object gets its own result.

## Architecture

```mermaid
flowchart LR
    U[Uploader] -->|PutObject incoming/| B[Private versioned S3 bucket]
    B -->|ObjectCreated: incoming/ only| L[.NET 10 Lambda]
    L -->|HeadObject for source version| B
    L -->|Conditional PutObject processed/| B
    L -->|Scoped logs permissions| C[CloudWatch Logs]
    T[CloudFormation / SAM] -->|creates bucket, function, role, notification| B
    T --> L
```

See [architecture](docs/architecture.md) and [code style](docs/code-style.md)
for implementation and security details.

## Deploy

Requirements: AWS SAM CLI, .NET 10 SDK, Docker (if using the container build),
and AWS credentials authorized to deploy the stack and create its resources.
The SAM .NET build uses Amazon.Lambda.Tools; ensure the global tools directory
(`$HOME/.dotnet/tools` on macOS/Linux) is on `PATH`. If needed, install it with
`dotnet tool install --global Amazon.Lambda.Tools`.
Choose an S3 bucket name that is globally unique; bucket names are
case-insensitive and cannot be reused while another account owns the name.

From this directory, validate and build:

```sh
sam validate --lint --template-file template.yaml
sam build --template-file template.yaml
```

For a Linux-container build, use this command instead:

```sh
sam build --use-container --template-file template.yaml
```

Deploy with a unique bucket name:

```sh
sam deploy --guided \
  --template-file .aws-sam/build/template.yaml \
  --parameter-overrides BucketName=your-globally-unique-bucket-name
```

The template's `ProcessorFunctionName` defaults to `s3tfp-file-processor`.
Override it when deploying another stack to the same AWS account and Region:

```sh
sam deploy --guided \
  --template-file .aws-sam/build/template.yaml \
  --parameter-overrides \
    BucketName=your-globally-unique-bucket-name \
    ProcessorFunctionName=your-unique-function-name
```

Upload test objects to `incoming/`; objects under other prefixes do not match
the notification filter. The Lambda environment variable `BUCKET_NAME` is
populated from the stack's `BucketName` parameter.

## Tests

Run the focused .NET tests:

```sh
dotnet test tests/S3FileProcessor.Tests/S3FileProcessor.Tests.csproj
```

The local tests cover text/PDF content types, URL-encoded event keys, filtering
outside `incoming/`, access-denied logging and failure propagation, and
duplicate-event conditional writes. Deployment and live CloudWatch checks
require an AWS account and are not run by the local test suite.

Local validation completed: all 7 .NET tests passed, `sam validate --lint`
passed, and `sam build` succeeded. No AWS deployment was performed.
