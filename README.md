# AWS Portfolio

This repository is a portfolio of small, independent projects built with
Amazon Web Services. Each mini-project lives in its own directory and includes
the code and project-specific documentation needed to understand, validate, and
deploy it.

## Projects

| Project | Description | Documentation |
| --- | --- | --- |
| [txt2audio](./txt2audio/) | Converts short UTF-8 text files uploaded to Amazon S3 into MP3 audio using Amazon Polly, AWS Lambda, and AWS SAM. | [Project README](./txt2audio/README.md) |
| [event-driven image processor](./image-processing-mini/) | Processes images uploaded to Amazon S3, creates JPEG thumbnails, and records processing details using SQS, Lambda, and DynamoDB. | [Project README](./image-processing-mini/README.md) |
| [serverless task manager](./srvls-tsk-mgr/) | Manages tasks through an API Gateway HTTP API, AWS Lambda, and DynamoDB. | [Project README](./srvls-tsk-mgr/README.md) |
| [automated receipt processing system](./arps/) | Extracts receipt data with Amazon Textract, stores it in DynamoDB, and emails a summary with Amazon SES. | [Project README](./arps/README.md) |
| [S3 file uploader](./upload-files2s3/) | Provides .NET and Python console apps that upload local files to private, encrypted, versioned S3 buckets. | [Project README](./upload-files2s3/README.md) |
| [S3 file processor](./s3tfp/) | Processes versioned S3 uploads under `incoming/` with a .NET Lambda and writes idempotent results under `processed/`. | [Project README](./s3tfp/README.md) |

More AWS portfolio projects can be added as sibling directories.

## Working with a project

Run commands from each project's directory so its template and configuration
are used. For example, for a SAM project:

```sh
cd txt2audio
sam validate --lint
sam build
sam deploy --guided
```

See each project's README for prerequisites, deployment details, usage, and
limitations.

## Code style checks

Install the pinned Python linter from the repository root:

```sh
python3 -m pip install -r requirements-dev.txt
ruff check .
```

The root `pyproject.toml` configures Ruff for Python 3.11-compatible code and
excludes generated build output. The root `.editorconfig` defines shared C#
formatting and analyzer rules. Check each .NET project from the repository root:

```sh
dotnet format s3tfp/src/S3FileProcessor.csproj --verify-no-changes
dotnet format s3tfp/tests/S3FileProcessor.Tests/S3FileProcessor.Tests.csproj --verify-no-changes
dotnet format upload-files2s3/dotnet_s3uploader/S3Uploader/S3Uploader.csproj --verify-no-changes
```
