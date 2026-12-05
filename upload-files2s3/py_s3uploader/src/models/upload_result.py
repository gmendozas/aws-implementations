from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class UploadResult:
    bucket_name: str
    object_key: str
    etag: Optional[str]
    version_id: Optional[str]
