# Code style

These conventions apply to the .NET Lambda and its SAM template.
The repository-root `.editorconfig` defines shared C# formatting and analyzer
rules. Run `dotnet format src/S3FileProcessor.csproj --verify-no-changes` and
`dotnet format tests/S3FileProcessor.Tests/S3FileProcessor.Tests.csproj --verify-no-changes`
from `s3tfp/`.

## C#

- Target .NET 10 with nullable reference types and implicit usings enabled.
- Use four spaces for indentation, PascalCase for types and public members,
  and camelCase for parameters and local variables.
- Keep S3 metadata and result writes in `src/Services/FileProcessor.cs`;
  keep event decoding, filtering, and invocation logging in `src/Function.cs`.
- Use asynchronous AWS SDK operations and allow unexpected failures to reach
  Lambda so its invocation status reflects the error.
- Never log credentials or object contents.

## AWS configuration

- Keep deployed resources, event filters, environment variables, and IAM
  permissions in `template.yaml`.
- Keep S3 Block Public Access and default encryption enabled.
- Scope S3 permissions to the exact input and output prefixes.
- Require bucket version IDs to ensure the idempotency key identifies the
  precise source version.

## Documentation and tests

- Document deployment parameters, architecture, and security boundaries in
  `README.md` and `docs/architecture.md`.
- Keep tests isolated from AWS by mocking `IAmazonS3`.
- Do not commit credentials, generated `.aws-sam/` output, or build artifacts.
