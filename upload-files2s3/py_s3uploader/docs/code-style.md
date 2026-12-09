# Code style

These conventions apply to the Python uploader and its configuration. The
shared CloudFormation template is at
[../../template.yaml](../../template.yaml).
The repository-root `pyproject.toml` configures Ruff; install the pinned
development dependency and run `ruff check .` from the repository root.

## Python

- Use Python 3.11-compatible syntax and four spaces for indentation.
- Use `snake_case` for variables and functions, and `UPPER_SNAKE_CASE` for
  module-level constants.
- Keep S3 operations in `src/services/s3_service.py` and upload result data in
  `src/models/upload_result.py`.
- Use `pathlib` for file paths and context managers for file access.
- Use standard-library modules before third-party imports and keep imports
  grouped.
- Use logging for operational messages and surface AWS and file errors.
- Use boto3's credential chain; never hard-code credentials.
- Pin dependencies in `requirements.txt`.

## AWS configuration

- Define deployed resources and IAM permissions in the shared
  `../../template.yaml`.
- Keep S3 Block Public Access, default encryption, and versioning enabled.
- Scope IAM actions and resources to the operation and bucket required.
- Do not commit credentials, local AWS configuration, or build output.

## Documentation

- Keep provisioning, setup, and usage instructions in `README.md`.
- Describe the resource flow and security boundaries in
  `docs/architecture.md`.
