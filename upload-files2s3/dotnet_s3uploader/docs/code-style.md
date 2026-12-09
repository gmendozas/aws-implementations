# Code style

These conventions apply to the C# uploader and its configuration. The shared
CloudFormation template is at [../../template.yaml](../../template.yaml).
The repository-root `.editorconfig` defines shared C# formatting and analyzer
rules. Run
`dotnet format dotnet_s3uploader/S3Uploader/S3Uploader.csproj --verify-no-changes`
from `upload-files2s3/`.

## C#

- Target .NET 10 and use nullable reference types and implicit usings.
- Use four spaces for indentation, PascalCase for types and public members,
  and camelCase for parameters and local variables.
- Keep S3 operations in `Services/S3Service.cs` and result data in the model.
- Use asynchronous AWS SDK operations and surface failures to the caller.
- Log the destination and errors without logging credentials or file contents.
- Use the AWS SDK credential chain; never hard-code credentials.
- Keep dependencies focused and pin NuGet package versions.

## AWS configuration

- Define deployed resources and IAM permissions in `template.yaml`.
- Keep S3 Block Public Access, default encryption, and versioning enabled.
- Scope IAM actions and resources to the operation and bucket required.
- Do not commit credentials, local AWS configuration, or build output.

## Documentation

- Keep provisioning, build, and usage instructions in the project
  `README.md`.
- Describe the resource flow and security boundaries in `docs/architecture.md`.
