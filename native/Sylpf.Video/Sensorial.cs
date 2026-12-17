using System.Diagnostics;
using System.Globalization;
using System.IO.Ports;
using System.Runtime.Versioning;
using System.Text;
using NAudio.Wave;
using OpenCvSharp;
using Sylpf.Vision;

namespace Sylpf.Sensory;

// ═══════════════════════════════════════════════════════════════════════
//  CONTRATOS
// ═══════════════════════════════════════════════════════════════════════

/// <summary>Sentido da visão: captura de quadros de uma câmera.</summary>
public interface IVision
{
    bool IsAvailable { get; }
    Mat CaptureFrame();
    string CaptureFrameToFile(string outputPath);
    void CaptureSequence(TimeSpan duration, Action<Mat> onFrame, int fps = 10, CancellationToken ct = default);
}

/// <summary>Sentido da audição: gravação de áudio.</summary>
public interface IAudio
{
    bool IsAvailable { get; }
    string Record(TimeSpan duration, string outputPath, CancellationToken ct = default);
    string RecordUntilSilence(string outputPath,
        double silenceThresholdDb = -40.0,
        TimeSpan? silenceDuration = null,
        TimeSpan? maxDuration = null,
        CancellationToken ct = default);
}

/// <summary>Sentido da fala: síntese de texto em voz.</summary>
public interface ISpeech
{
    bool IsAvailable { get; }
    IReadOnlyList<string> AvailableVoices { get; }
    void Speak(string text);
    Task SpeakAsync(string text, CancellationToken ct = default);
}

/// <summary>Sentido do movimento: comando a atuadores.</summary>
public interface IMotion
{
    bool IsAvailable { get; }
    Task MoveAsync(MotionCommand command, CancellationToken ct = default);
    Task StopAsync();
}

// ═══════════════════════════════════════════════════════════════════════
//  DTOs
// ═══════════════════════════════════════════════════════════════════════

public enum Direction { Forward, Backward, Left, Right, RotateLeft, RotateRight }

/// <summary>Comando de movimento. <paramref name="Speed"/> ∈ [0,1].</summary>
public readonly record struct MotionCommand(
    Direction Direction,
    double Speed = 0.5,
    TimeSpan? Duration = null)
{
    public MotionCommand Validate()
    {
        if (Speed is < 0.0 or > 1.0)
            throw new ArgumentOutOfRangeException(nameof(Speed), "A velocidade deve estar entre 0 e 1.");
        if (Duration is { } d && d <= TimeSpan.Zero)
            throw new ArgumentOutOfRangeException(nameof(Duration));
        return this;
    }
}

// ═══════════════════════════════════════════════════════════════════════
//  IMPLEMENTAÇÕES PADRÃO
// ═══════════════════════════════════════════════════════════════════════

// ─── VER ──────────────────────────────────────────────────────────────

public sealed class VisionSensor : IVision, IDisposable
{
    private readonly VideoCapture _camera;

    public VisionSensor(int deviceIndex = 0)
    {
        _camera = new VideoCapture(deviceIndex);
        if (!_camera.IsOpened())
        {
            _camera.Dispose();
            throw new InvalidOperationException(
                $"Não foi possível abrir a câmera (índice {deviceIndex}).");
        }
    }

    public bool IsAvailable => _camera.IsOpened();

    public Mat CaptureFrame()
    {
        var frame = new Mat();
        if (!_camera.Read(frame) || frame.Empty())
        {
            frame.Dispose();
            throw new InvalidOperationException("Falha ao capturar quadro da câmera.");
        }
        return frame;
    }

    public string CaptureFrameToFile(string outputPath)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(outputPath);
        using var frame = CaptureFrame();
        return ImageProcessor.SaveImage(frame, outputPath);
    }

    /// <summary>
    /// Captura quadros em sequência. O <see cref="Mat"/> entregue ao callback
    /// é descartado após o retorno — clone-o se precisar persistir.
    /// </summary>
    public void CaptureSequence(
        TimeSpan duration,
        Action<Mat> onFrame,
        int fps = 10,
        CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(onFrame);
        if (fps < 1) throw new ArgumentOutOfRangeException(nameof(fps));

        var interval = TimeSpan.FromSeconds(1.0 / fps);
        var sw = Stopwatch.StartNew();
        var nextCapture = TimeSpan.Zero;

        while (sw.Elapsed < duration && !ct.IsCancellationRequested)
        {
            if (sw.Elapsed >= nextCapture)
            {
                using var frame = CaptureFrame();
                onFrame(frame);
                nextCapture += interval;
            }
            else
            {
                Thread.Sleep(1);
            }
        }
    }

    public void Dispose() => _camera.Dispose();
}

// ─── OUVIR ────────────────────────────────────────────────────────────

public sealed class AudioSensor : IAudio, IDisposable
{
    private const int SampleRate = 44_100;
    private const int BufferMs   = 100;

    public bool IsAvailable => WaveInEvent.DeviceCount > 0;

    public string Record(TimeSpan duration, string outputPath, CancellationToken ct = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(outputPath);
        if (duration <= TimeSpan.Zero)
            throw new ArgumentOutOfRangeException(nameof(duration));
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(outputPath))!);

        using var waveIn = new WaveInEvent
        {
            WaveFormat = new WaveFormat(SampleRate, 1),
            BufferMilliseconds = BufferMs
        };
        using var writer = new WaveFileWriter(outputPath, waveIn.WaveFormat);
        waveIn.DataAvailable += (_, e) => writer.Write(e.Buffer, 0, e.BytesRecorded);

        waveIn.StartRecording();
        try
        {
            if (ct.WaitHandle.WaitOne(duration))
                ct.ThrowIfCancellationRequested();
        }
        finally
        {
            waveIn.StopRecording();
        }
        return outputPath;
    }

    public string RecordUntilSilence(
        string outputPath,
        double silenceThresholdDb = -40.0,
        TimeSpan? silenceDuration = null,
        TimeSpan? maxDuration = null,
        CancellationToken ct = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(outputPath);
        if (silenceThresholdDb is < -100.0 or > 0.0)
            throw new ArgumentOutOfRangeException(nameof(silenceThresholdDb),
                "O limiar de silêncio deve estar entre -100 dB e 0 dB.");

        var silenceWindow = silenceDuration ?? TimeSpan.FromSeconds(1.5);
        var max           = maxDuration     ?? TimeSpan.FromSeconds(30);
        if (silenceWindow <= TimeSpan.Zero || max <= TimeSpan.Zero || max > TimeSpan.FromMinutes(5))
            throw new ArgumentOutOfRangeException(nameof(maxDuration), "Os limites devem ser positivos e a duração máxima não pode passar de 5 minutos.");
        int silentNeeded  = Math.Max(1, (int)(silenceWindow.TotalMilliseconds / BufferMs));
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(outputPath))!);

        using var waveIn = new WaveInEvent
        {
            WaveFormat = new WaveFormat(SampleRate, 1),
            BufferMilliseconds = BufferMs
        };
        using var writer = new WaveFileWriter(outputPath, waveIn.WaveFormat);

        int consecutiveSilent = 0;
        var stop = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);

        waveIn.DataAvailable += (_, e) =>
        {
            writer.Write(e.Buffer, 0, e.BytesRecorded);

            double rms = ComputeRms(e.Buffer, e.BytesRecorded);
            double db  = 20.0 * Math.Log10(rms + 1e-12);

            if (db < silenceThresholdDb)
            {
                if (++consecutiveSilent >= silentNeeded) stop.TrySetResult();
            }
            else
            {
                consecutiveSilent = 0;
            }
        };

        using var reg = ct.Register(() => stop.TrySetCanceled(ct));

        waveIn.StartRecording();
        try
        {
            stop.Task.Wait(max);
        }
        catch (AggregateException ex)
            when (ex.InnerException is TaskCanceledException && ct.IsCancellationRequested)
        {
            // cancelamento gracioso
        }
        finally
        {
            waveIn.StopRecording();
        }
        return outputPath;
    }

    private static double ComputeRms(byte[] buffer, int bytesRecorded)
    {
        int samples = bytesRecorded / 2;
        if (samples == 0) return 0.0;

        double sumSq = 0.0;
        for (int i = 0; i < bytesRecorded; i += 2)
        {
            short s = BitConverter.ToInt16(buffer, i);
            double n = s / 32768.0;
            sumSq += n * n;
        }
        return Math.Sqrt(sumSq / samples);
    }

    public void Dispose() { /* recurso é criado por método; nada a liberar */ }
}

// ─── FALAR ────────────────────────────────────────────────────────────

/// <summary>Síntese de voz nativa do Windows (<c>System.Speech</c>).</summary>
[SupportedOSPlatform("windows")]
public sealed class WindowsSpeech : ISpeech, IDisposable
{
    private readonly System.Speech.Synthesis.SpeechSynthesizer _synth = new();

    public bool IsAvailable => true;

    public IReadOnlyList<string> AvailableVoices =>
        _synth.GetInstalledVoices().Select(v => v.VoiceInfo.Name).ToArray();

    public void Speak(string text)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(text);
        _synth.Speak(text);
    }

    public Task SpeakAsync(string text, CancellationToken ct = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(text);
        return Task.Run(() =>
        {
            _synth.SpeakAsyncCancelAll();
            using (ct.Register(() => _synth.SpeakAsyncCancelAll()))
            {
                _synth.Speak(text);
            }
        }, ct);
    }

    public void Dispose() => _synth.Dispose();
}

/// <summary>
/// Fallback multiplataforma: delega a <c>say</c> (macOS), <c>espeak-ng</c>
/// (Linux) ou PowerShell <c>Add-Type</c> (Windows).
/// </summary>
public sealed class ProcessSpeech : ISpeech
{
    private static string? Engine =>
        OperatingSystem.IsWindows() ? FindExecutable("powershell.exe", "powershell") :
        OperatingSystem.IsMacOS() ? FindExecutable("say") :
        OperatingSystem.IsLinux() ? FindExecutable("espeak-ng", "espeak") : null;

    public bool IsAvailable => Engine is not null;

    public IReadOnlyList<string> AvailableVoices => Array.Empty<string>();

    public void Speak(string text)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(text);
        var psi = BuildProcess(text);
        using var p = Process.Start(psi)
            ?? throw new InvalidOperationException("Não foi possível iniciar o sintetizador.");
        p.WaitForExit();
        if (p.ExitCode != 0)
            throw new InvalidOperationException($"O sintetizador terminou com código {p.ExitCode}.");
    }

    public Task SpeakAsync(string text, CancellationToken ct = default) =>
        Task.Run(() =>
        {
            var psi = BuildProcess(text);
            using var p = Process.Start(psi)!;
            using var reg = ct.Register(() => { try { p.Kill(true); } catch { } });
            p.WaitForExit();
            ct.ThrowIfCancellationRequested();
            if (p.ExitCode != 0)
                throw new InvalidOperationException($"O sintetizador terminou com código {p.ExitCode}.");
        }, ct);

    private static ProcessStartInfo BuildProcess(string text)
    {
        var executable = Engine
            ?? throw new NotSupportedException(OperatingSystem.IsLinux()
                ? "Síntese indisponível. Instale espeak-ng ou espeak na imagem Linux."
                : "Nenhum sintetizador de voz compatível foi encontrado.");
        var psi = new ProcessStartInfo(executable) { UseShellExecute = false, CreateNoWindow = true };
        if (OperatingSystem.IsWindows())
        {
            // O texto segue como dado no ambiente; nunca é interpolado no código PowerShell.
            const string script = "Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Speak($env:SYLPF_SPEECH_TEXT)";
            psi.ArgumentList.Add("-NoProfile");
            psi.ArgumentList.Add("-NonInteractive");
            psi.ArgumentList.Add("-Command");
            psi.ArgumentList.Add(script);
            psi.Environment["SYLPF_SPEECH_TEXT"] = text;
        }
        else
        {
            psi.ArgumentList.Add(text);
        }
        return psi;
    }

    private static string? FindExecutable(params string[] names)
    {
        var path = Environment.GetEnvironmentVariable("PATH") ?? string.Empty;
        foreach (var directory in path.Split(Path.PathSeparator, StringSplitOptions.RemoveEmptyEntries))
        foreach (var name in names)
        {
            var candidate = Path.Combine(directory, name);
            if (File.Exists(candidate)) return candidate;
        }
        return null;
    }
}

// ─── MOVER ────────────────────────────────────────────────────────────

/// <summary>
/// Controlador genérico via porta serial. O protocolo é texto ASCII:
/// <c>M &lt;F|B|L|R|Q|E&gt; &lt;speed:0.00&gt; &lt;duration_ms&gt;\n</c>
/// e <c>S\n</c> para parada imediata.
/// </summary>
public sealed class SerialMotionController : IMotion, IDisposable
{
    private readonly string _portName;
    private readonly int _baudRate;
    private readonly SemaphoreSlim _gate = new(1, 1);
    private SerialPort? _port;
    private volatile bool _disposed;

    public SerialMotionController(string portName, int baudRate = 115_200)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(portName);
        if (baudRate <= 0) throw new ArgumentOutOfRangeException(nameof(baudRate));
        _portName = portName;
        _baudRate = baudRate;
        TryReconnect();
    }

    public bool IsAvailable => !_disposed && _port?.IsOpen == true;

    public async Task MoveAsync(MotionCommand command, CancellationToken ct = default)
    {
        command.Validate();
        char code = command.Direction switch
        {
            Direction.Forward    => 'F',
            Direction.Backward   => 'B',
            Direction.Left       => 'L',
            Direction.Right      => 'R',
            Direction.RotateLeft => 'Q',
            Direction.RotateRight=> 'E',
            _ => throw new ArgumentOutOfRangeException(nameof(command))
        };
        int ms = (int)(command.Duration?.TotalMilliseconds ?? 0);
        var speed = command.Speed.ToString("F2", CultureInfo.InvariantCulture);
        await WriteAsync($"M {code} {speed} {ms}\n", ct);
    }

    public Task StopAsync() => WriteAsync("S\n", CancellationToken.None);

    private async Task WriteAsync(string payload, CancellationToken ct)
    {
        ObjectDisposedException.ThrowIf(_disposed, this);
        await _gate.WaitAsync(ct);
        try
        {
            ObjectDisposedException.ThrowIf(_disposed, this);
            var bytes = Encoding.ASCII.GetBytes(payload);
            Exception? lastError = null;
            for (var attempt = 0; attempt < 3; attempt++)
            {
                ct.ThrowIfCancellationRequested();
                try
                {
                    if (_port?.IsOpen != true) TryReconnect();
                    if (_port?.IsOpen != true) throw new IOException($"Porta serial {_portName} indisponível.");
                    await _port.BaseStream.WriteAsync(bytes, ct);
                    await _port.BaseStream.FlushAsync(ct);
                    return;
                }
                catch (Exception ex) when (ex is IOException or InvalidOperationException or UnauthorizedAccessException)
                {
                    lastError = ex;
                    ClosePort();
                    if (attempt < 2) await Task.Delay(TimeSpan.FromMilliseconds(200 * (attempt + 1)), ct);
                }
            }
            throw new IOException($"Falha ao transmitir pela porta serial {_portName} após 3 tentativas.", lastError);
        }
        finally { _gate.Release(); }
    }

    private void TryReconnect()
    {
        if (_disposed) return;
        try
        {
            ClosePort();
            _port = new SerialPort(_portName, _baudRate) { NewLine = "\n", WriteTimeout = 2000 };
            _port.Open();
        }
        catch (Exception ex) when (ex is IOException or InvalidOperationException or UnauthorizedAccessException or ArgumentException)
        {
            ClosePort();
        }
    }

    private void ClosePort()
    {
        try { _port?.Close(); } catch (IOException) { }
        _port?.Dispose();
        _port = null;
    }

    public void Dispose()
    {
        _gate.Wait();
        try
        {
            if (_disposed) return;
            _disposed = true;
            ClosePort();
        }
        finally { _gate.Release(); }
    }
}

/// <summary>
/// Controlador "nulo" para testes ou ambientes sem atuador: apenas registra
/// os comandos via evento.
/// </summary>
public sealed class NullMotionController : IMotion
{
    public event Action<MotionCommand>? Moved;
    public event Action? Stopped;

    public bool IsAvailable => true;

    public Task MoveAsync(MotionCommand command, CancellationToken ct = default)
    {
        Moved?.Invoke(command.Validate());
        return Task.CompletedTask;
    }

    public Task StopAsync()
    {
        Stopped?.Invoke();
        return Task.CompletedTask;
    }
}

// ═══════════════════════════════════════════════════════════════════════
//  FACHADA
// ═══════════════════════════════════════════════════════════════════════

/// <summary>
/// Fachada de percepção e resposta. Injete as implementações desejadas;
/// sentidos ausentes ficam indisponíveis e lançam
/// <see cref="NotSupportedException"/> quando chamados.
/// </summary>
public sealed class Sensorial : IDisposable
{
    public IVision? Vision { get; init; }
    public IAudio?  Audio  { get; init; }
    public ISpeech? Speech { get; init; }
    public IMotion? Motion { get; init; }

    public Sensorial() { }

    /// <summary>Constrói a fachada para uso por integrações Python/.NET.</summary>
    public Sensorial(IVision? vision, IAudio? audio, ISpeech? speech, IMotion? motion)
    {
        Vision = vision;
        Audio = audio;
        Speech = speech;
        Motion = motion;
    }

    // ─── VER ─────────────────────────────────────────────────────────

    public Mat Ver()
    {
        Ensure(Vision, nameof(Vision));
        return Vision!.CaptureFrame();
    }

    public string Ver(string outputPath)
    {
        Ensure(Vision, nameof(Vision));
        return Vision!.CaptureFrameToFile(outputPath);
    }

    public void Ver(TimeSpan duration, Action<Mat> onFrame, int fps = 10, CancellationToken ct = default)
    {
        Ensure(Vision, nameof(Vision));
        Vision!.CaptureSequence(duration, onFrame, fps, ct);
    }

    /// <summary>Captura uma sequência limitada de quadros para uma pasta local.</summary>
    public int Ver(TimeSpan duration, string outputDirectory, int fps = 10)
    {
        Ensure(Vision, nameof(Vision));
        ArgumentException.ThrowIfNullOrWhiteSpace(outputDirectory);
        if (duration <= TimeSpan.Zero || duration > TimeSpan.FromSeconds(30))
            throw new ArgumentOutOfRangeException(nameof(duration), "A sequência deve durar de 0 a 30 segundos.");
        if (fps is < 1 or > 10)
            throw new ArgumentOutOfRangeException(nameof(fps), "A taxa deve ficar entre 1 e 10 quadros por segundo.");

        var pasta = Path.GetFullPath(outputDirectory);
        Directory.CreateDirectory(pasta);
        var quantidade = 0;
        Vision!.CaptureSequence(duration, frame =>
        {
            var destino = Path.Combine(pasta, $"quadro_{quantidade:D4}.jpg");
            ImageProcessor.SaveImage(frame, destino);
            quantidade++;
        }, fps, CancellationToken.None);
        return quantidade;
    }

    // ─── OUVIR ───────────────────────────────────────────────────────

    public string Ouvir(TimeSpan duration, string outputPath, CancellationToken ct = default)
    {
        Ensure(Audio, nameof(Audio));
        return Audio!.Record(duration, outputPath, ct);
    }

    public string Ouvir(string outputPath, CancellationToken ct = default)
    {
        Ensure(Audio, nameof(Audio));
        return Audio!.RecordUntilSilence(outputPath, ct: ct);
    }

    // ─── FALAR ───────────────────────────────────────────────────────

    public void Falar(string texto)
    {
        Ensure(Speech, nameof(Speech));
        Speech!.Speak(texto);
    }

    public Task FalarAsync(string texto, CancellationToken ct = default)
    {
        Ensure(Speech, nameof(Speech));
        return Speech!.SpeakAsync(texto, ct);
    }

    // ─── MOVER ───────────────────────────────────────────────────────

    public Task MoverAsync(Direction direcao, double velocidade = 0.5,
                           TimeSpan? duracao = null, CancellationToken ct = default)
    {
        Ensure(Motion, nameof(Motion));
        return Motion!.MoveAsync(new MotionCommand(direcao, velocidade, duracao), ct);
    }

    public Task PararAsync()
    {
        Ensure(Motion, nameof(Motion));
        return Motion!.StopAsync();
    }

    private static void Ensure(object? sense, string name)
    {
        if (sense is null)
            throw new NotSupportedException(
                $"O sentido '{name}' não foi configurado em Sensorial.");
    }

    public void Dispose()
    {
        (Vision as IDisposable)?.Dispose();
        (Audio  as IDisposable)?.Dispose();
        (Speech as IDisposable)?.Dispose();
        (Motion as IDisposable)?.Dispose();
    }
}
