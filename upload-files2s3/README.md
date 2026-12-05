# S3 upload examples

This folder contains two independent examples that provision a private,
encrypted, versioned S3 bucket and an upload-only IAM policy, then upload a
local file to a specified bucket and object key:

- [.NET uploader](dotnet_s3uploader/README.md)
- [Python uploader](py_s3uploader/README.md)

Both implementations use the shared [CloudFormation template](template.yaml).
Deploy it once for each implementation you plan to use, with separate stack
names to create independent buckets and IAM policies. Follow each linked
README for language-specific setup and upload instructions.
