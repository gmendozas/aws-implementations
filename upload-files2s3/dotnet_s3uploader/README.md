# Upload local files to Amazon S3

This project provisions a private S3 bucket and a dedicated IAM managed policy,
then uses a small .NET console application to upload a local file to a
caller-selected object key.

## Project structure

```text
dotnet_s3uploader/
├── S3Uploader/
│   ├── Program.cs
│   ├── Services/
│   │   └── S3Service.cs
│   ├── Models/
│   │   └── UploadResult.cs
│   ├── appsettings.json
│   └── S3Uploader.csproj
├── docs/
│   ├── architecture.md
│   └── code-style.md
```

The shared infrastructure is defined in
[../template.yaml](../template.yaml).

## Requirements

- .NET 10 SDK.
- AWS CLI credentials authorized to create the CloudFormation stack.
- An AWS profile or other SDK credential-chain identity with the deployed
  upload policy attached.

The application uses the AWS SDK for .NET default credential chain. Credentials
are not read from `appsettings.json` or stored in this project. Configure the
region in `S3Uploader/appsettings.json`, or override it with `AWS_REGION`.

## Provision the bucket and policy

From the parent `upload-files2s3/` directory, deploy the shared CloudFormation
template with a .NET-specific stack name:

```sh
aws cloudformation deploy \
  --template-file template.yaml \
  --stack-name upload-files2s3-dotnet \
  --capabilities CAPABILITY_IAM \
  --region us-east-1
```

Get the bucket name and policy ARN from the stack outputs:

```sh
aws cloudformation describe-stacks \
  --stack-name upload-files2s3-dotnet \
  --query 'Stacks[0].Outputs'
```

Attach the `UploadPolicyArn` output to the IAM role, user, or permission-set
role used by the application. This policy grants only `s3:PutObject` on objects
in this bucket. It does not create an IAM principal or grant permissions to
list, read, or delete objects. Use an appropriately managed identity rather
than putting credentials in source files.

The stack retains the bucket when deleted so existing objects and versions are
not removed with the stack. Empty the bucket and remove retained resources
deliberately if you later want to delete them.

## Build and upload

Build the application:

```sh
dotnet build dotnet_s3uploader/S3Uploader/S3Uploader.csproj
```

Upload a file by providing its local path, the deployed bucket name, and the
desired object key:

```sh
dotnet run --project dotnet_s3uploader/S3Uploader -- \
  ./path/to/file.txt \
  BUCKET_NAME \
  uploads/file.txt
```

The command reports the destination and returned version ID when available.
Use `AWS_PROFILE` to select a named AWS CLI profile; `AWS_REGION` overrides the
region in `appsettings.json`.

The application uses a single `PutObject` request, which supports objects up
to 5 GB. Multipart uploads for larger files are not included.

## Documentation

- [Architecture](docs/architecture.md): resources, upload flow, and IAM scope.
- [Code style](docs/code-style.md): C# and CloudFormation conventions.
