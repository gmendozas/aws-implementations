using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

using Amazon.S3;
using Amazon.S3.Model;

using S3FileProcessor.Models;

namespace S3FileProcessor.Services;

public sealed class FileProcessor
{
    private const string InputPrefix = "incoming/";
    private const string OutputPrefix = "processed/";

    private readonly IAmazonS3 _s3Client;

    public FileProcessor(IAmazonS3 s3Client)
    {
        ArgumentNullException.ThrowIfNull(s3Client);
        _s3Client = s3Client;
    }

    public async Task<ProcessingResult> ProcessAsync(
        string bucketName,
        string objectKey,
        string versionId)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(bucketName);
        ArgumentException.ThrowIfNullOrWhiteSpace(objectKey);
        ArgumentException.ThrowIfNullOrWhiteSpace(versionId);

        if (!objectKey.StartsWith(InputPrefix, StringComparison.Ordinal))
        {
            throw new ArgumentException(
                $"The object key must start with '{InputPrefix}'.",
                nameof(objectKey));
        }

        var metadata = await _s3Client.GetObjectMetadataAsync(
            new GetObjectMetadataRequest
            {
                BucketName = bucketName,
                Key = objectKey,
                VersionId = versionId,
            });

        var outputKey = BuildOutputKey(bucketName, objectKey, versionId);
        var result = new ProcessingResult(
            bucketName,
            objectKey,
            versionId,
            metadata.Headers.ContentType ?? "application/octet-stream",
            metadata.ContentLength,
            metadata.ETag,
            outputKey);

        try
        {
            await _s3Client.PutObjectAsync(new PutObjectRequest
            {
                BucketName = bucketName,
                Key = outputKey,
                ContentBody = JsonSerializer.Serialize(result),
                ContentType = "application/json",
                IfNoneMatch = "*",
            });
        }
        catch (AmazonS3Exception exception)
            when (exception.StatusCode == HttpStatusCode.PreconditionFailed
                || exception.ErrorCode == "PreconditionFailed")
        {
            return result with { AlreadyProcessed = true };
        }

        return result;
    }

    private static string BuildOutputKey(
        string bucketName,
        string objectKey,
        string versionId)
    {
        var identity = Encoding.UTF8.GetBytes(
            $"{bucketName}\n{objectKey}\n{versionId}");
        var digest = Convert.ToHexString(SHA256.HashData(identity)).ToLowerInvariant();
        return $"{OutputPrefix}{digest}.json";
    }
}
