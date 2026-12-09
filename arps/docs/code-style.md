# Code style

These conventions apply to the Python Lambda handler and SAM template.
The repository-root `pyproject.toml` configures Ruff; install the pinned
development dependency and run `ruff check .` from the repository root.

## Python

- Use Python 3.11-compatible syntax and four spaces for indentation.
- Use `snake_case` for variables and functions, and `UPPER_SNAKE_CASE` for
  module-level constants.
- Keep the Lambda entry point named `handler` and make SQS batch event handling
  explicit.
- Prefer standard-library modules before third-party imports; keep imports
  grouped and separated by a blank line.
- Use `logging` for operational messages and do not log extracted receipt
  contents.
- Validate file suffixes and size before calling Textract. Report failed SQS
  message IDs so the queue can retry or route messages to its dead-letter queue.
- Keep AWS clients at module scope for reuse across Lambda invocations.
- Keep normalized fields and the SES email aligned with Textract's
  `AnalyzeExpense` response shape.

## AWS SAM and configuration

- Define AWS resources, IAM permissions, environment variables, event filters,
  SQS event source mapping, and retry settings in `template.yaml`.
- Grant the Lambda only the permissions it needs; scope SES sending to the
  configured sender identity and DynamoDB writes to the project table.
- Use CloudFormation references for resource names and ARNs instead of
  hard-coding them.
- Do not add dependencies without need. `boto3` is included in the Lambda
  Python runtime.
- Do not commit credentials, private keys, local environment files, SAM build
  output, or personal deployment configuration.

## Documentation

- Keep deployment and usage instructions in `README.md`.
- Put architecture and implementation conventions in `docs/`.
- Write architecture diagrams in Mermaid format.
