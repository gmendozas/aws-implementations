using System.Text.Json.Serialization;

namespace S3FileProcessor.Models;

public sealed record ProcessingResult(
    string SourceBucket,
    string SourceKey,
    string SourceVersionId,
    string ContentType,
    long ContentLength,
    string ETag,
    string OutputKey)
{
    [JsonIgnore]
    public bool AlreadyProcessed { get; init; }
}
