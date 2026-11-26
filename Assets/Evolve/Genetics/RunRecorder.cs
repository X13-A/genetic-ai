using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using Evolve.Core;

namespace Evolve.Genetics
{
    /// <summary>Writes the generations of a run to a run file.</summary>
    public sealed class RunRecorder : IDisposable
    {
        private readonly BinaryWriter _writer;
        private readonly int _populationSize;
        private readonly int _genomeLength;

        public RunRecorder(string path, string metadata, int populationSize, int genomeLength)
        {
            _populationSize = populationSize;
            _genomeLength = genomeLength;

            string directory = Path.GetDirectoryName(path);
            if (!string.IsNullOrEmpty(directory))
                Directory.CreateDirectory(directory);

            var stream = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.Read);
            _writer = new BinaryWriter(stream, Encoding.UTF8);
            _writer.Write(RunFile.Magic);
            _writer.Write(RunFile.Version);
            _writer.Write(populationSize);
            _writer.Write(genomeLength);
            _writer.Write(metadata ?? string.Empty);
            _writer.Flush();
        }

        /// <summary>Writes one generation.</summary>
        /// <param name="population">Individuals from the best to the worst.</param>
        public void Write<TEvaluation>(int generation, IReadOnlyList<Individual<TEvaluation>> population)
            where TEvaluation : struct, IEvaluation
        {
            if (population.Count != _populationSize)
                throw new ArgumentException("Population size does not match the run file.", nameof(population));

            _writer.Write(generation);
            foreach (var individual in population)
            {
                if (individual.Genome.Length != _genomeLength)
                    throw new ArgumentException("Genome length does not match the run file.", nameof(population));

                _writer.Write(individual.Fitness);
                foreach (float weight in individual.Genome.Weights)
                    _writer.Write(weight);
            }
            _writer.Flush();
        }

        public void Dispose() => _writer.Dispose();
    }
}
