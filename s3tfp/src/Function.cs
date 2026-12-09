using System.Net;

using Amazon.Lambda.Core;
using Amazon.Lambda.S3Events;
using Amazon.Lambda.Serialization.SystemTextJson;
using Amazon.S3;
using Amazon.S3.Model;
using S3FileProcessor.Services;

[assembly: LambdaSerializer(typeof(DefaultLambdaJsonSerializer))]

namespace S3FileProcessor;

public sealed class Function
{
    private const string InputPrefix = "incoming/";

    private readonly FileProcessor _fileProcessor;
    private readonly string _bucketName;

    public Function()
        : this(
            new FileProcessor(new AmazonS3Client()),
            Environment.GetEnvironmentVariable("BUCKET_NAME")
                ?? throw new InvalidOperationException(
                    "The BUCKET_NAME environment variable is required."))
    {
    }

    public Function(FileProcessor fileProcessor, string bucketName)
    {
        ArgumentNullException.ThrowIfNull(fileProcessor);
        ArgumentException.ThrowIfNullOrWhiteSpace(bucketName);

        _fileProcessor = fileProcessor;
        _bucketName = bucketName;
    }

    public async Task Handler(S3Event input, ILambdaContext context)
    {
        ArgumentNullException.ThrowIfNull(input);
        ArgumentNullException.ThrowIfNull(context);

        foreach (var record in input.Records)
        {
            var eventBucket = record.S3.Bucket.Name;
            if (!string.Equals(eventBucket, _bucketName, StringComparison.Ordinal))
            {
                throw new InvalidDataException(
                    $"Event bucket '{eventBucket}' does not match configured bucket.");
            }

            var objectKey = record.S3.Object.KeyDecoded;
            if (string.IsNullOrWhiteSpace(objectKey))
            {
                throw new InvalidDataException("The S3 event contains an empty object key.");
            }

            if (!objectKey.StartsWith(InputPrefix, StringComparison.Ordinal))
            {
                context.Logger.LogLine(
                    $"Skipped object outside {InputPrefix}: s3://{eventBucket}/{objectKey}");
                continue;
            }

            var versionId = record.S3.Object.VersionId;
            if (string.IsNullOrWhiteSpace(versionId))
            {
                throw new InvalidDataException(
                    $"S3 event for '{objectKey}' does not contain a version ID.");
            }

            try
            {
                var result = await _fileProcessor.ProcessAsync(
                    eventBucket,
                    objectKey,
                    versionId);

                if (result.AlreadyProcessed)
                {
                    context.Logger.LogLine(
                        $"Skipped duplicate event for s3://{eventBucket}/{objectKey} " +
                        $"version {versionId}; result is s3://{eventBucket}/{result.OutputKey}");
                }
                else
                {
                    context.Logger.LogLine(
                        $"Processed s3://{eventBucket}/{objectKey} version {versionId} " +
                        $"as s3://{eventBucket}/{result.OutputKey}; " +
                        $"content-type={result.ContentType}; bytes={result.ContentLength}");
                }
            }
            catch (AmazonS3Exception exception)
                when (exception.ErrorCode == "AccessDenied"
                    || exception.StatusCode == HttpStatusCode.Forbidden)
            {
                context.Logger.LogLine(
                    $"S3 access denied while processing s3://{eventBucket}/{objectKey}: " +
                    exception.Message);
                throw;
            }
        }
    }
}
