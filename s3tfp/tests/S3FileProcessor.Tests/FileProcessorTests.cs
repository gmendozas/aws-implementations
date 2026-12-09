using System.Net;
using System.Text.Json;

using Amazon.S3;
using Amazon.S3.Model;

using Moq;

using S3FileProcessor.Models;
using S3FileProcessor.Services;

using Xunit;

namespace S3FileProcessor.Tests;

public sealed class FileProcessorTests
{
    private const string BucketName = "example-bucket";
    private const string ObjectKey = "incoming/reports/receipt.pdf";
    private const string VersionId = "version-123";

    [Theory]
    [InlineData("application/pdf")]
    [InlineData("text/plain")]
    public async Task ProcessAsyncWritesSourceMetadataToProcessedPrefix(
        string contentType)
    {
        var s3Client = CreateS3Client(contentType);
        var processor = new FileProcessor(s3Client.Object);

        var result = await processor.ProcessAsync(BucketName, ObjectKey, VersionId);

        Assert.Equal(contentType, result.ContentType);
        Assert.Equal(128, result.ContentLength);
        Assert.Equal("\"etag-123\"", result.ETag);
        Assert.StartsWith("processed/", result.OutputKey);
        Assert.EndsWith(".json", result.OutputKey);
        Assert.False(result.AlreadyProcessed);

        s3Client.Verify(client => client.GetObjectMetadataAsync(
            It.Is<GetObjectMetadataRequest>(request =>
                request.BucketName == BucketName
                && request.Key == ObjectKey
                && request.VersionId == VersionId),
            It.IsAny<CancellationToken>()), Times.Once);
        s3Client.Verify(client => client.PutObjectAsync(
            It.Is<PutObjectRequest>(request =>
                request.BucketName == BucketName
                && request.Key == result.OutputKey
                && request.ContentType == "application/json"
                && request.IfNoneMatch == "*"
                && JsonDocument.Parse(request.ContentBody).RootElement
                    .GetProperty(nameof(ProcessingResult.SourceVersionId))
                    .GetString() == VersionId),
            It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task ProcessAsyncTreatsExistingConditionalResultAsDuplicate()
    {
        var s3Client = CreateS3Client();
        var preconditionFailed = new AmazonS3Exception("Object already exists.")
        {
            ErrorCode = "PreconditionFailed",
            StatusCode = HttpStatusCode.PreconditionFailed,
        };
        s3Client.SetupSequence(client => client.PutObjectAsync(
                It.IsAny<PutObjectRequest>(),
                It.IsAny<CancellationToken>()))
            .ReturnsAsync(new PutObjectResponse())
            .ThrowsAsync(preconditionFailed)
            .ReturnsAsync(new PutObjectResponse());
        var processor = new FileProcessor(s3Client.Object);

        var firstDelivery = await processor.ProcessAsync(
            BucketName,
            ObjectKey,
            VersionId);
        var duplicateDelivery = await processor.ProcessAsync(
            BucketName,
            ObjectKey,
            VersionId);
        var newVersion = await processor.ProcessAsync(
            BucketName,
            ObjectKey,
            "version-456");

        Assert.False(firstDelivery.AlreadyProcessed);
        Assert.True(duplicateDelivery.AlreadyProcessed);
        Assert.Equal(firstDelivery.OutputKey, duplicateDelivery.OutputKey);
        Assert.NotEqual(firstDelivery.OutputKey, newVersion.OutputKey);
    }

    [Fact]
    public async Task ProcessAsyncRejectsKeysOutsideInputPrefix()
    {
        var s3Client = new Mock<IAmazonS3>();
        var processor = new FileProcessor(s3Client.Object);

        await Assert.ThrowsAsync<ArgumentException>(
            () => processor.ProcessAsync(BucketName, "other/file.pdf", VersionId));

        s3Client.VerifyNoOtherCalls();
    }

    private static Mock<IAmazonS3> CreateS3Client(
        string contentType = "application/pdf")
    {
        var s3Client = new Mock<IAmazonS3>();
        s3Client.Setup(client => client.GetObjectMetadataAsync(
                It.IsAny<GetObjectMetadataRequest>(),
                It.IsAny<CancellationToken>()))
            .ReturnsAsync(new GetObjectMetadataResponse
            {
                Headers = { ContentType = contentType },
                ContentLength = 128,
                ETag = "\"etag-123\"",
            });
        s3Client.Setup(client => client.PutObjectAsync(
                It.IsAny<PutObjectRequest>(),
                It.IsAny<CancellationToken>()))
            .ReturnsAsync(new PutObjectResponse());

        return s3Client;
    }
}
