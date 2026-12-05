namespace S3Uploader.Models;

public sealed record UploadResult(
    string BucketName,
    string ObjectKey,
    string? ETag,
    string? VersionId);
