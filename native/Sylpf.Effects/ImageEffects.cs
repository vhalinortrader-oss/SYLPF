using OpenCvSharp;
using Sylpf.Vision;

namespace Sylpf.Effects;

/// <summary>
/// Efeitos de processamento de imagem baseados em OpenCV.
/// Todos os métodos carregam a imagem de <c>inputPath</c>, aplicam o efeito,
/// salvam o resultado em <c>outputPath</c> e retornam este último caminho.
/// </summary>
public static class ImageEffects
{
    // -----------------------------------------------------------------
    // Constantes de validação
    // -----------------------------------------------------------------
    private const double MinContrast    = 0.0;
    private const double MaxContrast    = 3.0;
    private const int    MinBrightness  = -100;
    private const int    MaxBrightness  = 100;
    private const int    MinKernelSize  = 3;
    private const int    MaxKernelSize  = 101;
    private const double MinGamma       = 0.1;
    private const double MaxGamma       = 5.0;

    public enum FlipDirection { Horizontal, Vertical, Both }

    // =================================================================
    // Brilho / Contraste / Gamma
    // =================================================================

    /// <summary>
    /// Ajusta brilho e contraste linearmente: <c>dst = src * contrast + brightness</c>.
    /// </summary>
    /// <param name="contrast">Multiplicador de contraste em <c>[0, 3]</c>. Padrão <c>1</c>.</param>
    /// <param name="brightness">Offset aditivo em <c>[-100, 100]</c>. Padrão <c>0</c>.</param>
    public static string AdjustBrightnessAndContrast(
        string inputPath,
        string outputPath,
        double contrast = 1.0,
        int brightness = 0)
    {
        ValidateBrightnessContrast(contrast, brightness);

        return ApplyToFile(inputPath, outputPath, source =>
        {
            var dst = new Mat();
            source.ConvertTo(dst, MatType.CV_8U, contrast, brightness);
            return dst;
        });
    }

    /// <summary>
    /// Aplica correção gamma: <c>dst = src^(1/gamma)</c>.
    /// Valores &gt; 1 clareiam; valores &lt; 1 escurecem.
    /// </summary>
    public static string AdjustGamma(
        string inputPath,
        string outputPath,
        double gamma = 1.0)
    {
        if (!double.IsFinite(gamma) || gamma < MinGamma || gamma > MaxGamma)
        {
            throw new ArgumentOutOfRangeException(
                nameof(gamma),
                $"O gamma deve estar entre {MinGamma} e {MaxGamma}.");
        }

        return ApplyToFile(inputPath, outputPath, source =>
        {
            using var lut = BuildGammaLut(gamma);
            var dst = new Mat();
            Cv2.LUT(source, lut, dst);
            return dst;
        });
    }

    // =================================================================
    // Suavização / Blur
    // =================================================================

    /// <summary>Desfoque gaussiano.</summary>
    /// <param name="kernelSize">Tamanho ímpar do kernel em <c>[3, 101]</c>.</param>
    public static string Blur(
        string inputPath,
        string outputPath,
        int kernelSize = 9)
    {
        ValidateKernelSize(kernelSize, nameof(kernelSize));

        return ApplyToFile(inputPath, outputPath, source =>
        {
            var dst = new Mat();
            Cv2.GaussianBlur(source, dst, new Size(kernelSize, kernelSize), 0);
            return dst;
        });
    }

    /// <summary>Desfoque de mediana — bom para remover ruído "sal e pimenta".</summary>
    public static string MedianBlur(
        string inputPath,
        string outputPath,
        int kernelSize = 5)
    {
        ValidateKernelSize(kernelSize, nameof(kernelSize));

        return ApplyToFile(inputPath, outputPath, source =>
        {
            var dst = new Mat();
            Cv2.MedianBlur(source, dst, kernelSize);
            return dst;
        });
    }

    /// <summary>Filtro bilateral — suaviza preservando bordas.</summary>
    public static string BilateralFilter(
        string inputPath,
        string outputPath,
        int diameter = 9,
        double sigmaColor = 75.0,
        double sigmaSpace = 75.0)
    {
        if (diameter <= 0)
        {
            throw new ArgumentOutOfRangeException(
                nameof(diameter),
                "O diâmetro deve ser positivo.");
        }
        if (!double.IsFinite(sigmaColor) || sigmaColor <= 0)
        {
            throw new ArgumentOutOfRangeException(nameof(sigmaColor));
        }
        if (!double.IsFinite(sigmaSpace) || sigmaSpace <= 0)
        {
            throw new ArgumentOutOfRangeException(nameof(sigmaSpace));
        }

        return ApplyToFile(inputPath, outputPath, source =>
        {
            var dst = new Mat();
            Cv2.BilateralFilter(source, dst, diameter, sigmaColor, sigmaSpace);
            return dst;
        });
    }

    // =================================================================
    // Nitidez / Bordas
    // =================================================================

    /// <summary>
    /// Nitidez via convolução Laplaciana 8-vizinhos (unsharp mask aproximado).
    /// </summary>
    /// <param name="amount">Intensidade em <c>[0, 5]</c>. <c>0</c> = identidade.</param>
    public static string Sharpen(
        string inputPath,
        string outputPath,
        double amount = 1.0)
    {
        if (!double.IsFinite(amount) || amount < 0.0 || amount > 5.0)
        {
            throw new ArgumentOutOfRangeException(
                nameof(amount),
                "A intensidade do sharpen deve estar entre 0 e 5.");
        }

        return ApplyToFile(inputPath, outputPath, source =>
        {
            using var kernel = BuildSharpenKernel(amount);
            var dst = new Mat();
            Cv2.Filter2D(source, dst, -1, kernel);
            return dst;
        });
    }

    /// <summary>Detecção de bordas via Canny (saída em tons de cinza).</summary>
    public static string DetectEdges(
        string inputPath,
        string outputPath,
        double threshold1 = 100.0,
        double threshold2 = 200.0)
    {
        if (!double.IsFinite(threshold1) || threshold1 < 0)
        {
            throw new ArgumentOutOfRangeException(nameof(threshold1));
        }
        if (!double.IsFinite(threshold2) || threshold2 < 0)
        {
            throw new ArgumentOutOfRangeException(nameof(threshold2));
        }
        if (threshold1 >= threshold2)
        {
            throw new ArgumentException(
                "O limiar inferior (threshold1) deve ser menor que o superior (threshold2).");
        }

        return ApplyToFile(inputPath, outputPath, source =>
        {
            using var gray = EnsureGrayscale(source);
            var dst = new Mat();
            Cv2.Canny(gray, dst, threshold1, threshold2);
            return dst;
        });
    }

    // =================================================================
    // Cor
    // =================================================================

    /// <summary>Converte para tons de cinza (1 canal).</summary>
    public static string ToGrayscale(string inputPath, string outputPath)
        => ApplyToFile(inputPath, outputPath, EnsureGrayscale);

    /// <summary>Aplica tom sépia.</summary>
    public static string Sepia(string inputPath, string outputPath)
    {
        return ApplyToFile(inputPath, outputPath, source =>
        {
            using var matrix = BuildSepiaMatrix();
            var dst = new Mat();
            Cv2.Transform(source, dst, matrix);
            return dst;
        });
    }

    /// <summary>Inverte as cores (negativo fotográfico).</summary>
    public static string Invert(string inputPath, string outputPath)
    {
        return ApplyToFile(inputPath, outputPath, source =>
        {
            var dst = new Mat();
            Cv2.BitwiseNot(source, dst);
            return dst;
        });
    }

    /// <summary>
    /// Equalização de histograma. Em imagens coloridas equaliza apenas o canal Y
    /// (YCrCb), preservando as cores.
    /// </summary>
    public static string EqualizeHistogram(string inputPath, string outputPath)
    {
        return ApplyToFile(inputPath, outputPath, source =>
        {
            // Já em tons de cinza: equaliza direto.
            if (source.Channels() == 1)
            {
                var grayDst = new Mat();
                Cv2.EqualizeHist(source, grayDst);
                return grayDst;
            }

            using var ycrcb = new Mat();
            Cv2.CvtColor(source, ycrcb, ColorConversionCodes.BGR2YCrCb);

            Mat[] channels = Cv2.Split(ycrcb);
            try
            {
                Cv2.EqualizeHist(channels[0], channels[0]);
                Cv2.Merge(channels, ycrcb);
            }
            finally
            {
                foreach (var c in channels) c.Dispose();
            }

            var dst = new Mat();
            Cv2.CvtColor(ycrcb, dst, ColorConversionCodes.YCrCb2BGR);
            return dst;
        });
    }

    /// <summary>
    /// Binarização / threshold. A imagem é convertida para cinza antes.
    /// </summary>
    public static string Threshold(
        string inputPath,
        string outputPath,
        double thresholdValue = 127.0,
        double maxValue = 255.0,
        ThresholdTypes type = ThresholdTypes.Binary)
    {
        if (!double.IsFinite(thresholdValue) || thresholdValue < 0 || thresholdValue > 255)
        {
            throw new ArgumentOutOfRangeException(nameof(thresholdValue));
        }
        if (!double.IsFinite(maxValue) || maxValue < 0 || maxValue > 255)
        {
            throw new ArgumentOutOfRangeException(nameof(maxValue));
        }

        return ApplyToFile(inputPath, outputPath, source =>
        {
            using var gray = EnsureGrayscale(source);
            var dst = new Mat();
            Cv2.Threshold(gray, dst, thresholdValue, maxValue, type);
            return dst;
        });
    }

    /// <summary>Posteriza a imagem reduzindo-a a <paramref name="levels"/> tons.</summary>
    public static string Posterize(string inputPath, string outputPath, int levels = 4)
    {
        if (levels < 2 || levels > 256)
        {
            throw new ArgumentOutOfRangeException(
                nameof(levels),
                "Os níveis devem estar entre 2 e 256.");
        }

        int step = 255 / (levels - 1);

        return ApplyToFile(inputPath, outputPath, source =>
        {
            using var lut = new Mat(1, 256, MatType.CV_8U);
            for (int i = 0; i < 256; i++)
            {
                int v = (int)Math.Min(255, Math.Round((double)i / step) * step);
                lut.Set(0, i, (byte)v);
            }

            var dst = new Mat();
            Cv2.LUT(source, lut, dst);
            return dst;
        });
    }

    // =================================================================
    // Geometria
    // =================================================================

    /// <summary>Espelha horizontalmente, verticalmente ou ambos.</summary>
    public static string Flip(
        string inputPath,
        string outputPath,
        FlipDirection direction = FlipDirection.Horizontal)
    {
        FlipMode flags = direction switch
        {
            FlipDirection.Horizontal => FlipMode.Y,   // eixo Y = espelho esquerda↔direita
            FlipDirection.Vertical   => FlipMode.X,   // eixo X = espelho topo↔base
            FlipDirection.Both       => FlipMode.XY,
            _ => throw new ArgumentOutOfRangeException(nameof(direction))
        };

        return ApplyToFile(inputPath, outputPath, source =>
        {
            var dst = new Mat();
            Cv2.Flip(source, dst, flags);
            return dst;
        });
    }

    /// <summary>Rotaciona 90, 180 ou 270 graus (sentido horário).</summary>
    public static string Rotate(string inputPath, string outputPath, int degrees)
    {
        RotateFlags flags = degrees switch
        {
            90  => RotateFlags.Rotate90Clockwise,
            180 => RotateFlags.Rotate180,
            270 => RotateFlags.Rotate90Counterclockwise,
            _   => throw new ArgumentOutOfRangeException(
                       nameof(degrees),
                       "O ângulo deve ser 90, 180 ou 270.")
        };

        return ApplyToFile(inputPath, outputPath, source =>
        {
            var dst = new Mat();
            Cv2.Rotate(source, dst, flags);
            return dst;
        });
    }

    /// <summary>
    /// Redimensiona a imagem. Pelo menos uma dimensão deve ser positiva.
    /// A outra pode ser <c>0</c> para ser calculada proporcionalmente.
    /// </summary>
    public static string Resize(
        string inputPath,
        string outputPath,
        int width,
        int height,
        InterpolationFlags interpolation = InterpolationFlags.Linear)
    {
        if (width <= 0 && height <= 0)
        {
            throw new ArgumentException(
                "Pelo menos uma das dimensões (largura/altura) deve ser positiva.");
        }

        return ApplyToFile(inputPath, outputPath, source =>
        {
            var dst = new Mat();
            Cv2.Resize(source, dst, new Size(width, height), interpolation: interpolation);
            return dst;
        });
    }

    // =================================================================
    // Composição (útil para encadear efeitos com uma única leitura/escrita)
    // =================================================================

    /// <summary>
    /// Aplica uma sequência de transformações <c>Mat → Mat</c> em uma única
    /// imagem, carregando-a uma única vez e salvando apenas o resultado final.
    /// Cada transformação deve retornar um novo <see cref="Mat"/>
    /// (responsabilidade de posse é transferida ao pipeline).
    /// </summary>
    public static string ApplyPipeline(
        string inputPath,
        string outputPath,
        params Func<Mat, Mat>[] transforms)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(inputPath);
        ArgumentException.ThrowIfNullOrWhiteSpace(outputPath);
        ArgumentNullException.ThrowIfNull(transforms);
        if (transforms.Length == 0)
        {
            throw new ArgumentException(
                "Pelo menos uma transformação deve ser fornecida.",
                nameof(transforms));
        }

        using var source = ImageProcessor.LoadImage(inputPath);

        Mat current = source;
        bool ownsCurrent = false;
        try
        {
            foreach (var transform in transforms)
            {
                if (transform is null)
                {
                    throw new ArgumentException(
                        "A lista de transformações não pode conter elementos nulos.",
                        nameof(transforms));
                }

                var next = transform(current)
                    ?? throw new InvalidOperationException(
                        "Uma transformação retornou null.");

                if (ownsCurrent)
                {
                    current.Dispose();
                }

                current = next;
                ownsCurrent = true;
            }

            return ImageProcessor.SaveImage(current, outputPath);
        }
        finally
        {
            if (ownsCurrent)
            {
                current.Dispose();
            }
        }
    }

    /// <summary>
    /// Variante de menor alocação para filtros compatíveis com operação in-place.
    /// Cada ação deve modificar a própria imagem e não guardar referência ao Mat.
    /// Use apenas quando todas as operações aceitam entrada e saída iguais.
    /// </summary>
    public static string ApplyPipelineInPlace(
        string inputPath,
        string outputPath,
        params Action<Mat>[] transforms)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(inputPath);
        ArgumentException.ThrowIfNullOrWhiteSpace(outputPath);
        ArgumentNullException.ThrowIfNull(transforms);
        if (transforms.Length == 0)
            throw new ArgumentException("Pelo menos uma transformação deve ser fornecida.", nameof(transforms));

        using var image = ImageProcessor.LoadImage(inputPath);
        foreach (var transform in transforms)
        {
            if (transform is null)
                throw new ArgumentException("A lista de transformações não pode conter elementos nulos.", nameof(transforms));
            transform(image);
        }
        return ImageProcessor.SaveImage(image, outputPath);
    }

    // =================================================================
    // Helpers privados
    // =================================================================

    /// <summary>
    /// Pipeline comum: valida caminhos, carrega, aplica a transformação e salva.
    /// Garante descarte correto tanto do <see cref="Mat"/> de entrada
    /// quanto do <see cref="Mat"/> produzido.
    /// </summary>
    private static string ApplyToFile(
        string inputPath,
        string outputPath,
        Func<Mat, Mat> transform)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(inputPath);
        ArgumentException.ThrowIfNullOrWhiteSpace(outputPath);
        ArgumentNullException.ThrowIfNull(transform);

        using var source = ImageProcessor.LoadImage(inputPath);
        using var result = transform(source);
        return ImageProcessor.SaveImage(result, outputPath);
    }

    /// <summary>
    /// Converte para tons de cinza tolerando entradas que já estejam em cinza.
    /// Sempre retorna um <see cref="Mat"/> novo (o chamador deve descartar).
    /// </summary>
    private static Mat EnsureGrayscale(Mat source) => source.Channels() switch
    {
        1 => source.Clone(),
        3 => Cv2.CvtColor(source, ColorConversionCodes.BGR2GRAY),
        4 => Cv2.CvtColor(source, ColorConversionCodes.BGRA2GRAY),
        _ => throw new InvalidOperationException(
                $"Número de canais não suportado: {source.Channels()}.")
    };

    private static void ValidateBrightnessContrast(double contrast, int brightness)
    {
        if (!double.IsFinite(contrast) || contrast < MinContrast || contrast > MaxContrast)
        {
            throw new ArgumentOutOfRangeException(
                nameof(contrast),
                $"O contraste deve estar entre {MinContrast} e {MaxContrast}.");
        }
        if (brightness < MinBrightness || brightness > MaxBrightness)
        {
            throw new ArgumentOutOfRangeException(
                nameof(brightness),
                $"O brilho deve estar entre {MinBrightness} e {MaxBrightness}.");
        }
    }

    private static void ValidateKernelSize(int kernelSize, string paramName)
    {
        if (kernelSize < MinKernelSize || kernelSize > MaxKernelSize || kernelSize % 2 == 0)
        {
            throw new ArgumentOutOfRangeException(
                paramName,
                $"O tamanho do kernel deve ser ímpar e estar entre {MinKernelSize} e {MaxKernelSize}.");
        }
    }

    /// <summary>
    /// Kernel Laplaciano 8-vizinhos: <c>center = 1 + 8*amount</c>, demais <c>= -amount</c>.
    /// A soma é sempre 1 (preserva luminância média).
    /// </summary>
    private static Mat BuildSharpenKernel(double amount)
    {
        var kernel = new Mat(3, 3, MatType.CV_64F);
        double center = 1.0 + 8.0 * amount;
        double edge = -amount;

        for (int r = 0; r < 3; r++)
        {
            for (int c = 0; c < 3; c++)
            {
                kernel.Set(r, c, (r == 1 && c == 1) ? center : edge);
            }
        }
        return kernel;
    }

    private static Mat BuildSepiaMatrix()
    {
        var m = new Mat(3, 3, MatType.CV_32F);
        m.Set(0, 0, 0.131f); m.Set(0, 1, 0.534f); m.Set(0, 2, 0.272f);
        m.Set(1, 0, 0.168f); m.Set(1, 1, 0.686f); m.Set(1, 2, 0.349f);
        m.Set(2, 0, 0.189f); m.Set(2, 1, 0.769f); m.Set(2, 2, 0.393f);
        return m;
    }

    private static Mat BuildGammaLut(double gamma)
    {
        var lut = new Mat(1, 256, MatType.CV_8U);
        double invGamma = 1.0 / gamma;

        for (int i = 0; i < 256; i++)
        {
            double v = Math.Pow(i / 255.0, invGamma) * 255.0;
            lut.Set(0, i, (byte)Math.Clamp(v, 0.0, 255.0));
        }
        return lut;
    }
}
