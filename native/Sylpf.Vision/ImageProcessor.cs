using OpenCvSharp;

namespace Sylpf.Vision;

public sealed class ImageInformation
{
    public int Width { get; init; }
    public int Height { get; init; }
    public int Channels { get; init; }
    public string FilePath { get; init; } = string.Empty;
}

public static class ImageProcessor
{
    public static ImageInformation GetInformation(string imagePath)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(imagePath);
        var fullPath = Path.GetFullPath(imagePath);
        if (!File.Exists(fullPath))
        {
            throw new FileNotFoundException("O arquivo de imagem não foi encontrado.", fullPath);
        }

        using var image = Cv2.ImRead(fullPath, ImreadModes.Unchanged);
        if (image.Empty())
        {
            throw new InvalidDataException($"Não foi possível ler a imagem '{fullPath}'.");
        }
        return new ImageInformation
        {
            Width = image.Width,
            Height = image.Height,
            Channels = image.Channels(),
            FilePath = fullPath,
        };
    }

    public static string Resize(
        string inputPath,
        string outputPath,
        int width,
        int height)
    {
        if (width is < 1 or > 16384 || height is < 1 or > 16384)
        {
            throw new ArgumentOutOfRangeException(
                nameof(width),
                "A largura e a altura precisam estar entre 1 e 16384 pixels.");
        }

        using var source = LoadImage(inputPath);
        using var resized = new Mat();
        Cv2.Resize(
            source,
            resized,
            new Size(width, height),
            interpolation: InterpolationFlags.Area);
        return SaveImage(resized, outputPath);
    }

    public static string ConvertToGrayscale(string inputPath, string outputPath)
    {
        using var source = LoadImage(inputPath);
        using var grayscale = new Mat();
        Cv2.CvtColor(source, grayscale, ColorConversionCodes.BGR2GRAY);
        return SaveImage(grayscale, outputPath);
    }

    public static Mat LoadImage(string imagePath)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(imagePath);
        var fullPath = Path.GetFullPath(imagePath);
        if (!File.Exists(fullPath))
        {
            throw new FileNotFoundException("O arquivo de imagem não foi encontrado.", fullPath);
        }

        var image = Cv2.ImRead(fullPath, ImreadModes.Color);
        if (image.Empty())
        {
            image.Dispose();
            throw new InvalidDataException($"Não foi possível ler a imagem '{fullPath}'.");
        }
        return image;
    }

    public static string SaveImage(Mat image, string outputPath)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(outputPath);
        var fullPath = Path.GetFullPath(outputPath);
        var directory = Path.GetDirectoryName(fullPath);
        if (!string.IsNullOrEmpty(directory))
        {
            Directory.CreateDirectory(directory);
        }
        if (!Cv2.ImWrite(fullPath, image))
        {
            throw new IOException($"Não foi possível salvar a imagem em '{fullPath}'.");
        }
        return fullPath;
    }
}
