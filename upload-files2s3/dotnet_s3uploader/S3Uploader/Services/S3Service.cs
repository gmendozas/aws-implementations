using Amazon.S3;
using Amazon.S3.Model;

using S3Uploader.Models;

namespace S3Uploader.Services;

public sealed class S3Service
{
    private readonly IAmazonS3 _s3Client;

    public S3Service(IAmazonS3 s3Client)
    {
        ArgumentNullException.ThrowIfNull(s3Client);
        _s3Client = s3Client;
    }

    public async Task<UploadResult> UploadFileAsync(
        string filePath,
        string bucketName,
        string objectKey)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(filePath);
        ArgumentException.ThrowIfNullOrWhiteSpace(bucketName);
        ArgumentException.ThrowIfNullOrWhiteSpace(objectKey);

        if (!File.Exists(filePath))
        {
            throw new FileNotFoundException(
                "The local file could not be found.",
                filePath);
        }

        var request = new PutObjectRequest
        {
            BucketName = bucketName,
            Key = objectKey,
            FilePath = filePath,
        };

        var response = await _s3Client.PutObjectAsync(request);
        return new UploadResult(
            bucketName,
            objectKey,
            response.ETag,
            response.VersionId);
    }
}
