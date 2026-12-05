# Python S3 uploader

This project provisions its own private, encrypted, versioned S3 bucket and an
upload-only IAM policy, then uploads a local file to a caller-selected object
key using Python and boto3.

The shared infrastructure is defined in
[../template.yaml](../template.yaml).

## Requirements

- Python 3.11 or newer.
- AWS CLI credentials authorized to create the CloudFormation stack.
- An AWS profile or other boto3 credential-chain identity with the deployed
  upload policy attached.

Credentials are not stored in `appsettings.json` or in source. The AWS Region
is read from `AWS_REGION` when set, otherwise from `appsettings.json`. boto3
uses the standard AWS credential chain, including `AWS_PROFILE`.

## Provision the bucket and policy

From the parent `upload-files2s3/` directory, deploy the shared CloudFormation
template with a Python-specific stack name:

```sh
aws cloudformation deploy \
  --template-file template.yaml \
  --stack-name upload-files2s3-python \
  --capabilities CAPABILITY_IAM \
  --region us-east-1
```

Get the bucket name and policy ARN from the stack outputs:

```sh
aws cloudformation describe-stacks \
  --stack-name upload-files2s3-python \
  --query 'Stacks[0].Outputs'
```

Attach the `UploadPolicyArn` output to the IAM role, user, or permission-set
role used by the application. This policy allows only `s3:PutObject` on objects
in the bucket. It does not create an IAM principal or grant permissions to
list, read, or delete objects. Use an appropriately managed identity rather
than putting credentials in source files.

The stack retains the bucket when deleted so existing objects and versions are
not removed with the stack. Empty the bucket and remove retained resources
deliberately if you later want to delete them.

## Install and upload

From this directory, create a virtual environment and install the pinned
dependency:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Upload a file with its local path, the deployed bucket name, and the desired
object key:

```sh
python -m src.main ./path/to/file.txt BUCKET_NAME uploads/file.txt
```

The command logs the destination and returned version ID when available. It
uses a single `PutObject` request, which supports objects up to 5 GB; multipart
uploads for larger files are not included.

## Tests and documentation

Run the unit tests from this directory:

```sh
python -m unittest discover -s tests -v
```

- [Architecture](docs/architecture.md): resources, upload flow, and IAM scope.
- [Code style](docs/code-style.md): Python and CloudFormation conventions.
