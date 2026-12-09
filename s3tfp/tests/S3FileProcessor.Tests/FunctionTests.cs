using System.Net;

using Amazon.Lambda.Core;
using Amazon.Lambda.S3Events;
using Amazon.S3;
using Amazon.S3.Model;

using Moq;

using S3FileProcessor.Services;

using Xunit;

namespace S3FileProcessor.Tests;

public sealed class FunctionTests
{
    private const string BucketName = "example-bucket";

    [Fact]
    public async Task HandlerDecodesKeyAndProcessesIncomingObject()
    {
        var s3Client = CreateS3Client();
        var function = new Function(
            new FileProcessor(s3Client.Object),
            BucketName);
        var logger = new Mock<ILambdaLogger>();
        var context = CreateContext(logger);

        await function.Handler(CreateEvent(
            "incoming/reports/file one.txt",
            "version-123"), context.Object);

        s3Client.Verify(client => client.GetObjectMetadataAsync(
            It.Is<GetObjectMetadataRequest>(request =>
                request.BucketName == BucketName
                && request.Key == "incoming/reports/file one.txt"
                && request.VersionId == "version-123"),
            It.IsAny<CancellationToken>()), Times.Once);
        logger.Verify(log => log.LogLine(
            It.Is<string>(message =>
                message.Contains("Processed s3://example-bucket/incoming/reports/file one.txt")
                && message.Contains("content-type=text/plain"))),
            Times.Once);
    }

    [Fact]
    public async Task HandlerSkipsObjectsOutsideIncomingPrefix()
    {
        var s3Client = new Mock<IAmazonS3>();
        var logger = new Mock<ILambdaLogger>();
        var context = CreateContext(logger);
        var function = new Function(
            new FileProcessor(s3Client.Object),
            BucketName);

        await function.Handler(CreateEvent("other/file.txt", "version-123"), context.Object);

        s3Client.VerifyNoOtherCalls();
        logger.Verify(log => log.LogLine(
            It.Is<string>(message => message.Contains("outside incoming/"))),
            Times.Once);
    }

    [Fact]
    public async Task HandlerLogsAndRethrowsAccessDenied()
    {
        var s3Client = new Mock<IAmazonS3>();
        s3Client.Setup(client => client.GetObjectMetadataAsync(
                It.IsAny<GetObjectMetadataRequest>(),
                It.IsAny<CancellationToken>()))
            .ThrowsAsync(new AmazonS3Exception("Access denied.")
            {
                ErrorCode = "AccessDenied",
                StatusCode = HttpStatusCode.Forbidden,
            });
        var logger = new Mock<ILambdaLogger>();
        var function = new Function(
            new FileProcessor(s3Client.Object),
            BucketName);

        await Assert.ThrowsAsync<AmazonS3Exception>(
            () => function.Handler(
                CreateEvent("incoming/file.txt", "version-123"),
                CreateContext(logger).Object));

        logger.Verify(log => log.LogLine(
            It.Is<string>(message => message.Contains("S3 access denied"))),
            Times.Once);
    }

    private static S3Event CreateEvent(string decodedKey, string versionId)
    {
        var encodedKey = Uri.EscapeDataString(decodedKey).Replace("%20", "+");
        return new S3Event
        {
            Records =
            [
                new S3Event.S3EventNotificationRecord
                {
                    S3 = new S3Event.S3Entity
                    {
                        Bucket = new S3Event.S3BucketEntity
                        {
                            Name = BucketName,
                        },
                        Object = new S3Event.S3ObjectEntity
                        {
                            Key = encodedKey,
                            VersionId = versionId,
                        },
                    },
                },
            ],
        };
    }

    private static Mock<IAmazonS3> CreateS3Client()
    {
        var s3Client = new Mock<IAmazonS3>();
        s3Client.Setup(client => client.GetObjectMetadataAsync(
                It.IsAny<GetObjectMetadataRequest>(),
                It.IsAny<CancellationToken>()))
            .ReturnsAsync(new GetObjectMetadataResponse
            {
                Headers = { ContentType = "text/plain" },
                ContentLength = 12,
                ETag = "\"text-etag\"",
            });
        s3Client.Setup(client => client.PutObjectAsync(
                It.IsAny<PutObjectRequest>(),
                It.IsAny<CancellationToken>()))
            .ReturnsAsync(new PutObjectResponse());
        return s3Client;
    }

    private static Mock<ILambdaContext> CreateContext(
        Mock<ILambdaLogger>? logger = null)
    {
        logger ??= new Mock<ILambdaLogger>();
        var context = new Mock<ILambdaContext>();
        context.SetupGet(value => value.Logger).Returns(logger.Object);
        return context;
    }
}
