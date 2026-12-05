import argparse
import json
import logging
import os
import sys
from pathlib import Path
from typing import Optional, Sequence

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from src.services.s3_service import S3Service

logger = logging.getLogger(__name__)


def _read_region() -> str:
    environment_region = os.environ.get("AWS_REGION")
    if environment_region and environment_region.strip():
        return environment_region.strip()

    settings_path = Path(__file__).resolve().parents[1] / "appsettings.json"
    with settings_path.open(encoding="utf-8") as settings_file:
        settings = json.load(settings_file)

    aws_settings = settings.get("AWS") if isinstance(settings, dict) else None
    region = aws_settings.get("Region") if isinstance(aws_settings, dict) else None
    if not isinstance(region, str) or not region.strip():
        raise ValueError("appsettings.json must define a non-empty AWS.Region value.")
    return region.strip()


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Upload a local file to an S3 bucket and object key."
    )
    parser.add_argument("file_path", type=Path, help="Path to the local file.")
    parser.add_argument("bucket_name", help="Destination S3 bucket.")
    parser.add_argument("object_key", help="Destination S3 object key.")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = _build_parser().parse_args(argv)

    try:
        s3_client = boto3.client("s3", region_name=_read_region())
        result = S3Service(s3_client).upload_file(
            args.file_path,
            args.bucket_name,
            args.object_key,
        )
    except ClientError as error:
        details = error.response.get("Error", {})
        logger.error(
            "S3 upload failed (%s): %s",
            details.get("Code", "unknown"),
            details.get("Message", str(error)),
        )
        return 1
    except BotoCoreError as error:
        logger.error("AWS request failed: %s", error)
        return 1
    except (OSError, ValueError) as error:
        logger.error("Upload failed: %s", error)
        return 1

    logger.info("Uploaded s3://%s/%s", result.bucket_name, result.object_key)
    if result.version_id:
        logger.info("Version ID: %s", result.version_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
