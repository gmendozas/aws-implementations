# Copilot instructions

## Repository overview

This is a small portfolio repository of independent AWS demos. Four projects
are AWS SAM applications with Python 3.11 Lambda handlers; `s3tfp/` is a .NET
10 SAM Lambda project, and `upload-files2s3/` contains independent .NET 10 and
Python S3 uploader apps with CloudFormation infrastructure. There is no root
package manager, shared build, or common application code. Work from the
relevant project directory and keep changes scoped to that project unless the
request is explicitly repository-wide.

Before changing a project, read its `README.md`, `docs/architecture.md`, and
`docs/code-style.md`. Its `template.yaml` is the source of truth for deployed
resources, permissions, environment variables, runtime, and handler entry
points. Preserve least-privilege IAM, private S3 buckets, input limits, and
documented retry/error behavior.

## Project map

- `txt2audio/`: S3 upload → EventBridge → `src/synthesize.py` → Polly →
  `src/store_audio.py` → private S3. Template: `txt2audio/template.yaml`.
  The two functions pass base64 MP3 through synchronous Lambda invocation;
  text and payload size are deliberately limited. No project-specific Python
  requirements file is present.
- `image-processing-mini/`: S3 upload → EventBridge → SQS/DLQ →
  `src/processor.py` → JPEG thumbnail in S3 and processing record in DynamoDB.
  Template: `image-processing-mini/template.yaml`. Pillow is declared in
  `src/requirements.txt`; build with Docker so its native dependency matches
  the Lambda Linux runtime.
- `srvls-tsk-mgr/`: API Gateway HTTP API → `src/task_api.py` → DynamoDB.
  Template: `srvls-tsk-mgr/template.yaml`; focused standard-library tests are
  in `tests/test_task_api.py`. This demo currently has no authentication and
  shares tasks among callers; do not imply it is safe for sensitive/public use.
- `arps/`: S3 upload → EventBridge → SQS/DLQs → `src/receipt_processor.py` →
  Textract `AnalyzeExpense` → DynamoDB and SES email. Template:
  `arps/template.yaml`. Sender and recipient emails are deployment parameters;
  the sender identity must be verified, and SES sandbox recipients must be
  verified too.
- `upload-files2s3/dotnet_s3uploader/`: .NET console app uploads a local file
  to a specified S3 bucket and object key. It uses the shared
  `upload-files2s3/template.yaml` infrastructure.
- `upload-files2s3/py_s3uploader/`: Python CLI with the same S3 upload
  behavior and independently provisioned resources from the shared template.
  Install dependencies from `requirements.txt`; attach the deployed policy to
  the AWS identity used by the app.
- `s3tfp/`: .NET 10 Lambda processes S3 object versions under `incoming/` and
  writes idempotent JSON results under `processed/`. Template:
  `s3tfp/template.yaml`; focused tests are in
  `s3tfp/tests/S3FileProcessor.Tests/`.
- Root `README.md` describes the portfolio. `.gitignore` excludes SAM output,
  local configuration, credentials, and build artifacts. The root
  `requirements-dev.txt` pins Ruff; `pyproject.toml` configures Python linting,
  and `.editorconfig` configures shared C# style rules.

## Build, test, and validation

Run commands from the indicated project directory; do not assume dependencies
or commands are installed globally. The local interpreter available during
validation was Python 3.9.6; deployed handlers target Python 3.11.

- Task manager unit tests (no third-party test runner needed):
  `cd srvls-tsk-mgr && python3 -m unittest discover -s tests -v`
- Receipt processor unit tests (no third-party test runner needed):
  `cd arps && python3 -m unittest discover -s tests -v`
- Run those `unittest` commands from the repository root as written. Running
  `python3 -m unittest discover -s tests -v` at the root fails because there
  is no root `tests/` directory.
- Python syntax check across all handlers and tests:
  from the repository root run
  `python3 -m compileall -q arps/src arps/tests image-processing-mini/src srvls-tsk-mgr/src srvls-tsk-mgr/tests txt2audio/src upload-files2s3/py_s3uploader/src upload-files2s3/py_s3uploader/tests`
- Python lint check from the repository root, after installing
  `requirements-dev.txt`: `ruff check .`
- .NET formatting and analyzer checks from the repository root:
  `dotnet format <project.csproj> --verify-no-changes` for each .NET project
  (the S3 file processor Lambda and tests, and the .NET S3 uploader).
- For each SAM project, validate and build from its directory:
  `sam validate --lint` then `sam build`. For `image-processing-mini`, use
  `sam build --use-container` (Docker required) to package Pillow correctly.
- For the .NET S3 uploader, run
  `dotnet build dotnet_s3uploader/S3Uploader/S3Uploader.csproj` from
  `upload-files2s3/`.
- For the Python S3 uploader, run
  `python3 -m unittest discover -s tests -v` from
  `upload-files2s3/py_s3uploader/`.
- For the S3 file processor, run
  `dotnet test tests/S3FileProcessor.Tests/S3FileProcessor.Tests.csproj` from
  `s3tfp/`, then `sam validate --lint` and `sam build`.
- AWS deployment is not part of local validation. Deploy
  `upload-files2s3/template.yaml` separately for each uploader with its own
  stack name. Automated tests are available in `srvls-tsk-mgr`, `arps`, the
  Python S3 uploader, and `s3tfp`.
- Deployment is an AWS-changing operation, not a local validation step. Only
  deploy when explicitly requested and AWS credentials/permissions are
  available. Use `sam deploy --guided` for a SAM project or follow the
  relevant uploader README for CloudFormation deployment instructions.

Previously recorded validation: the task manager tests passed (2 tests), the
ARPS tests passed (6 tests), and the repository-wide `compileall` command
passed. During the S3 file processor change, its .NET tests passed (7 tests),
`sam validate --lint` passed, and `sam build` succeeded. AWS deployment was not
performed. Tool availability varies by environment; Docker is required for the
image processor's container build. Do not report unrun commands as passing.
No CI test/build pipeline is configured: the only GitHub Actions workflow,
`.github/workflows/merge-dev-into-master.yml`, merges `dev` into `master` and
does not validate code.

## Change conventions and behavioral constraints

- Keep Python compatible with the project's Python 3.11 Lambda runtime, use
  four-space indentation, focused helpers, explicit input validation, and
  surfaced failures. Initialize reusable AWS clients at module scope as the
  neighboring handlers do.
- Update the relevant project README or architecture/style docs when behavior,
  setup, limits, or AWS resource flow changes. Templates and code must agree:
  handler names, environment variables, IAM actions/resources, event filters,
  timeouts, and retry settings are coupled.
- Keep each demo's documented contract intact unless the request changes it.
  Notable limits: text-to-audio accepts up to 3,000 characters; image processing
  accepts up to 10 MiB and makes thumbnails up to 256x256; task titles are
  limited to 200 characters and descriptions to 2,000 characters. Image suffix
  filters are lowercase. Image and receipt S3/EventBridge/SQS delivery is
  at-least-once.
- The AWS SDK (`boto3`) is available in the Lambda runtime and is not listed in
  the projects' dependency files. Do not add a dependency or install tooling
  without a need; for image processing, keep Pillow in its existing
  `src/requirements.txt`.
- Never commit credentials, private keys, `.env` files, personal
  `samconfig.toml`, or generated `.aws-sam/` output. Avoid deploying AWS
  resources or changing shared infrastructure unless the task calls for it.
- Trust this guide for repository structure and validated local checks; search
  further only when a requirement needs detail not covered here or these
  instructions are demonstrably incomplete or incorrect.
