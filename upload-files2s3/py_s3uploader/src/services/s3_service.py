from pathlib import Path
from typing import Mapping, Protocol

from src.models.upload_result import UploadResult


class S3Client(Protocol):
    def put_object(self, **kwargs: object) -> Mapping[str, object]:
        ...


class S3Service:
    def __init__(self, s3_client: S3Client) -> None:
        self._s3_client = s3_client

    def upload_file(
        self,
        file_path: Path,
        bucket_name: str,
        object_key: str,
    ) -> UploadResult:
        if not bucket_name.strip():
            raise ValueError("Bucket name must not be empty.")
        if not object_key.strip():
            raise ValueError("Object key must not be empty.")
        if not file_path.is_file():
            raise FileNotFoundError(
                "The local file could not be found: {}".format(file_path)
            )

        content_length = file_path.stat().st_size
        with file_path.open("rb") as file_stream:
            response = self._s3_client.put_object(
                Bucket=bucket_name,
                Key=object_key,
                Body=file_stream,
                ContentLength=content_length,
            )

        etag = response.get("ETag")
        version_id = response.get("VersionId")
        return UploadResult(
            bucket_name=bucket_name,
            object_key=object_key,
            etag=etag if isinstance(etag, str) else None,
            version_id=version_id if isinstance(version_id, str) else None,
        )
