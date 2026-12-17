using OpenCvSharp;

namespace Sylpf.Video;

/// <summary>Olho digital da SYLPF: captura uma fotografia sob solicitação explícita.</summary>
/// <remarks>A captura produz pixels; a interpretação semântica da imagem é feita por outro componente.</remarks>
public static class WebcamCapture
{
    public static string CapturePhoto(
        string outputPath,
        int deviceIndex = 0,
        int width = 1280,
        int height = 720)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(outputPath);
        if (deviceIndex < 0)
        {
            throw new ArgumentOutOfRangeException(nameof(deviceIndex), "O índice da webcam não pode ser negativo.");
        }
        if (width < 1 || height < 1)
        {
            throw new ArgumentOutOfRangeException(
                nameof(width),
                "A largura e a altura precisam ser positivas.");
        }

        var fullPath = Path.GetFullPath(outputPath);
        var directory = Path.GetDirectoryName(fullPath);
        if (!string.IsNullOrEmpty(directory))
        {
            Directory.CreateDirectory(directory);
        }

        using var camera = new VideoCapture(deviceIndex, VideoCaptureAPIs.DSHOW);
        if (!camera.IsOpened())
        {
            throw new IOException($"Não foi possível abrir a webcam {deviceIndex}.");
        }

        camera.Set(VideoCaptureProperties.FrameWidth, width);
        camera.Set(VideoCaptureProperties.FrameHeight, height);
        using var frame = new Mat();
        if (!camera.Read(frame) || frame.Empty())
        {
            throw new IOException("A webcam não forneceu um quadro de imagem.");
        }
        if (!Cv2.ImWrite(fullPath, frame))
        {
            throw new IOException($"Não foi possível salvar a foto em '{fullPath}'.");
        }

        return fullPath;
    }
}
