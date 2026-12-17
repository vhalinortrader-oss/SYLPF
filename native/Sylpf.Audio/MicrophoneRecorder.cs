using NAudio.Wave;

namespace Sylpf.Audio;

/// <summary>Ouvido digital da SYLPF: captura áudio apenas após iniciar explicitamente a gravação.</summary>
public sealed class MicrophoneRecorder : IDisposable
{
    private readonly object _sync = new();
    private WaveInEvent? _input;
    private WaveFileWriter? _writer;
    private ManualResetEventSlim? _stopped;
    private Exception? _recordingError;
    private string? _outputPath;

    public static string[] GetDevices()
    {
        return Enumerable.Range(0, WaveIn.DeviceCount)
            .Select(index => WaveIn.GetCapabilities(index).ProductName)
            .ToArray();
    }

    public void StartRecording(
        string outputPath,
        int deviceNumber = 0,
        int sampleRate = 44100,
        int channels = 1)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(outputPath);
        if (sampleRate is < 8000 or > 192000)
        {
            throw new ArgumentOutOfRangeException(
                nameof(sampleRate),
                "A taxa de amostragem deve estar entre 8 kHz e 192 kHz.");
        }
        if (channels is not (1 or 2))
        {
            throw new ArgumentOutOfRangeException(
                nameof(channels),
                "O número de canais deve ser 1 ou 2.");
        }
        if (deviceNumber < 0 || deviceNumber >= WaveIn.DeviceCount)
        {
            throw new ArgumentOutOfRangeException(
                nameof(deviceNumber),
                "O dispositivo de microfone selecionado não está disponível.");
        }

        var fullPath = Path.GetFullPath(outputPath);
        if (!string.Equals(Path.GetExtension(fullPath), ".wav", StringComparison.OrdinalIgnoreCase))
        {
            throw new ArgumentException("O arquivo de saída precisa usar a extensão .wav.", nameof(outputPath));
        }
        var directory = Path.GetDirectoryName(fullPath);
        if (!string.IsNullOrEmpty(directory))
        {
            Directory.CreateDirectory(directory);
        }

        lock (_sync)
        {
            if (_input is not null)
            {
                throw new InvalidOperationException("Já existe uma gravação em andamento.");
            }

            var input = new WaveInEvent
            {
                DeviceNumber = deviceNumber,
                WaveFormat = new WaveFormat(sampleRate, 16, channels),
                BufferMilliseconds = 100,
            };
            WaveFileWriter writer;
            try
            {
                writer = new WaveFileWriter(fullPath, input.WaveFormat);
            }
            catch
            {
                input.Dispose();
                throw;
            }
            _stopped?.Dispose();
            _input = input;
            _writer = writer;
            _stopped = new ManualResetEventSlim(false);
            _recordingError = null;
            _outputPath = fullPath;
            input.DataAvailable += OnDataAvailable;
            input.RecordingStopped += OnRecordingStopped;

            try
            {
                input.StartRecording();
            }
            catch
            {
                input.DataAvailable -= OnDataAvailable;
                input.RecordingStopped -= OnRecordingStopped;
                input.Dispose();
                writer.Dispose();
                _input = null;
                _writer = null;
                _stopped.Dispose();
                _stopped = null;
                throw;
            }
        }
    }

    public string StopRecording()
    {
        WaveInEvent input;
        ManualResetEventSlim stopped;
        string outputPath;

        lock (_sync)
        {
            input = _input ?? throw new InvalidOperationException(
                "Não há gravação de áudio em andamento.");
            stopped = _stopped!;
            outputPath = _outputPath!;
        }

        input.StopRecording();
        if (!stopped.Wait(TimeSpan.FromSeconds(10)))
        {
            throw new TimeoutException("O microfone não encerrou a gravação no prazo esperado.");
        }

        lock (_sync)
        {
            if (_recordingError is not null)
            {
                throw new IOException("Falha ao gravar o áudio.", _recordingError);
            }
        }

        return outputPath;
    }

    private void OnDataAvailable(object? sender, WaveInEventArgs eventArgs)
    {
        lock (_sync)
        {
            try
            {
                _writer?.Write(eventArgs.Buffer, 0, eventArgs.BytesRecorded);
            }
            catch (Exception error)
            {
                _recordingError = error;
            }
        }
    }

    private void OnRecordingStopped(object? sender, StoppedEventArgs eventArgs)
    {
        WaveInEvent? input;
        Exception? cleanupError = eventArgs.Exception;
        lock (_sync)
        {
            try
            {
                _writer?.Dispose();
            }
            catch (Exception error)
            {
                cleanupError ??= error;
            }
            _writer = null;
            input = _input;
            _recordingError ??= cleanupError;
        }

        if (input is not null)
        {
            input.DataAvailable -= OnDataAvailable;
            input.RecordingStopped -= OnRecordingStopped;
            try
            {
                input.Dispose();
            }
            catch (Exception error)
            {
                lock (_sync)
                {
                    _recordingError ??= error;
                }
            }
        }

        lock (_sync)
        {
            if (ReferenceEquals(_input, input))
            {
                _input = null;
            }
            _stopped?.Set();
        }
    }

    public void Dispose()
    {
        bool recording;
        lock (_sync)
        {
            recording = _input is not null;
        }
        if (recording)
        {
            StopRecording();
        }

        lock (_sync)
        {
            _stopped?.Dispose();
            _stopped = null;
        }
    }
}
