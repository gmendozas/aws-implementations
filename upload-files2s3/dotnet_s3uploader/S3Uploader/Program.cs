using System.Text.Json;

using Amazon;
using Amazon.Runtime;
using Amazon.S3;

using S3Uploader.Models;
using S3Uploader.Services;

namespace S3Uploader;

internal static class Program
{
    private static async Task<int> Main(string[] args)
    {
        if (args.Length != 3)
        {
            Console.Error.WriteLine(
                "Usage: S3Uploader <local-file-path> <bucket-name> <object-key>");
            return 2;
        }

        try
        {
            var region = ReadRegion();
            using var s3Client = new AmazonS3Client(
                RegionEndpoint.GetBySystemName(region));
            var s3Service = new S3Service(s3Client);

            UploadResult result = await s3Service.UploadFileAsync(
                args[0],
                args[1],
                args[2]);

            Console.WriteLine(
                $"Uploaded s3://{result.BucketName}/{result.ObjectKey}");
            if (!string.IsNullOrWhiteSpace(result.VersionId))
            {
                Console.WriteLine($"Version ID: {result.VersionId}");
            }

            return 0;
        }
        catch (AmazonS3Exception exception)
        {
            Console.Error.WriteLine(
                $"S3 upload failed ({exception.ErrorCode}): {exception.Message}");
            return 1;
        }
        catch (AmazonClientException exception)
        {
            Console.Error.WriteLine($"AWS request failed: {exception.Message}");
            return 1;
        }
        catch (Exception exception) when (
            exception is IOException
                or UnauthorizedAccessException
                or ArgumentException
                or JsonException)
        {
            Console.Error.WriteLine($"Upload failed: {exception.Message}");
            return 1;
        }
    }

    private static string ReadRegion()
    {
        var environmentRegion = Environment.GetEnvironmentVariable("AWS_REGION");
        if (!string.IsNullOrWhiteSpace(environmentRegion))
        {
            return environmentRegion;
        }

        var settingsPath = Path.Combine(AppContext.BaseDirectory, "appsettings.json");
        using var settings = JsonDocument.Parse(File.ReadAllText(settingsPath));

        if (!settings.RootElement.TryGetProperty("AWS", out var awsSettings)
            || !awsSettings.TryGetProperty("Region", out var regionSetting)
            || regionSetting.ValueKind != JsonValueKind.String)
        {
            throw new InvalidDataException(
                "appsettings.json must define a non-empty AWS.Region value.");
        }

        var configuredRegion = regionSetting.GetString();
        if (string.IsNullOrWhiteSpace(configuredRegion))
        {
            throw new InvalidDataException(
                "appsettings.json must define a non-empty AWS.Region value.");
        }

        return configuredRegion;
    }
}
