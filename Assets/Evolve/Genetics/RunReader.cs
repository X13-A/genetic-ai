using System;
using System.IO;
using System.Text;
using Evolve.Core;

namespace Evolve.Genetics
{
    /// <summary>Reads the generations of a run file.</summary>
    /// <remarks>The run can still be in progress. <see cref="GenerationCount"/> increases while the recorder writes.</remarks>
    public sealed class RunReader : IDisposable
    {
        private readonly FileStream _stream;
        private readonly BinaryReader _reader;
        private readonly long _headerSize;
        private readonly long _recordSize;
        private readonly byte[] _genomeBytes;

        public RunReader(string path)
        {
            _stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
            _reader = new BinaryReader(_stream, Encoding.UTF8);

            if (_reader.ReadInt32() != RunFile.Magic)
                throw new InvalidDataException($"'{path}' is not a run file.");
            int version = _reader.ReadInt32();
            if (version != RunFile.Version)
                throw new InvalidDataException($"Run file version {version} is not supported.");

            PopulationSize = _reader.ReadInt32();
            GenomeLength = _reader.ReadInt32();
            Metadata = _reader.ReadString();
            _headerSize = _stream.Position;
            _recordSize = RunFile.RecordSize(PopulationSize, GenomeLength);
            _genomeBytes = new byte[GenomeLength * sizeof(float)];
        }

        public int PopulationSize { get; }

        public int GenomeLength { get; }

        public string Metadata { get; }

        public int GenerationCount => (int)((_stream.Length - _headerSize) / _recordSize);

        /// <summary>Reads the individuals of a generation, from the best to the worst.</summary>
        public RecordedIndividual[] ReadGeneration(int index, out int generation)
        {
            if (index < 0 || index >= GenerationCount)
                throw new ArgumentOutOfRangeException(nameof(index));

            _stream.Position = _headerSize + index * _recordSize;
            generation = _reader.ReadInt32();

            var individuals = new RecordedIndividual[PopulationSize];
            for (int i = 0; i < individuals.Length; i++)
            {
                float fitness = _reader.ReadSingle();
                ReadExactly(_genomeBytes);
                var weights = new float[GenomeLength];
                Buffer.BlockCopy(_genomeBytes, 0, weights, 0, _genomeBytes.Length);
                individuals[i] = new RecordedIndividual(new Genome(weights), fitness);
            }
            return individuals;
        }

        public void Dispose() => _reader.Dispose();

        private void ReadExactly(byte[] buffer)
        {
            int offset = 0;
            while (offset < buffer.Length)
            {
                int read = _stream.Read(buffer, offset, buffer.Length - offset);
                if (read == 0)
                    throw new EndOfStreamException();
                offset += read;
            }
        }
    }
}
