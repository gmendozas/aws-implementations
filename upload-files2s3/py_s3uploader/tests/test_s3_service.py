import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from botocore.exceptions import ClientError

from src.main import main
from src.services.s3_service import S3Service


class FakeS3Client:
    def __init__(self):
        self.uploaded_bytes = None
        self.request = None

    def put_object(self, **kwargs):
        self.request = kwargs
        self.uploaded_bytes = kwargs["Body"].read()
        return {"ETag": '"abc123"', "VersionId": "version-1"}


class FailingS3Client:
    def put_object(self, **kwargs):
        raise ClientError(
            {"Error": {"Code": "AccessDenied", "Message": "Upload denied."}},
            "PutObject",
        )


class S3ServiceTests(unittest.TestCase):
    def test_upload_file_sends_bytes_and_returns_s3_metadata(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            file_path = Path(temporary_directory) / "receipt.txt"
            file_path.write_bytes(b"sample receipt")
            client = FakeS3Client()

            result = S3Service(client).upload_file(
                file_path,
                "example-bucket",
                "uploads/receipt.txt",
            )

        self.assertEqual(client.uploaded_bytes, b"sample receipt")
        self.assertEqual(client.request["Bucket"], "example-bucket")
        self.assertEqual(client.request["Key"], "uploads/receipt.txt")
        self.assertEqual(result.etag, '"abc123"')
        self.assertEqual(result.version_id, "version-1")

    def test_upload_file_rejects_missing_local_file(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            missing_path = Path(temporary_directory) / "missing-file.txt"
            client = FakeS3Client()

            with self.assertRaises(FileNotFoundError):
                S3Service(client).upload_file(
                    missing_path,
                    "example-bucket",
                    "uploads/missing.txt",
                )

            self.assertIsNone(client.request)

    def test_main_reports_aws_client_errors(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            file_path = Path(temporary_directory) / "receipt.txt"
            file_path.write_bytes(b"sample receipt")

            with patch("src.main.boto3.client", return_value=FailingS3Client()):
                with self.assertLogs("src.main", level="ERROR") as captured:
                    exit_code = main(
                        [str(file_path), "example-bucket", "uploads/receipt.txt"]
                    )

        self.assertEqual(exit_code, 1)
        self.assertIn("AccessDenied", captured.output[0])


if __name__ == "__main__":
    unittest.main()
