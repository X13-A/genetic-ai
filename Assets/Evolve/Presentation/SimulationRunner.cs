using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Evolve.Core;
using Evolve.Genetics;
using Evolve.Housing;
using Evolve.Simulation;
using Evolve.Wind;
using UnityEngine;

namespace Evolve.Presentation
{
    /// <summary>Runs the house evolution on a worker thread, records it, and shows the current best house.</summary>
    public sealed class SimulationRunner : MonoBehaviour
    {
        [SerializeField] private SimulationConfig _config;
        [SerializeField] private HouseView _bestHouseView;
        [SerializeField, Min(1)] private int _maxGenerations = 500;
        [SerializeField] private bool _recordRun = true;

        private readonly object _gate = new object();
        private readonly List<GenerationReport> _pendingReports = new List<GenerationReport>();
        private readonly List<GenerationReport> _history = new List<GenerationReport>();
        private Genome _pendingBest;
        private CancellationTokenSource _cancellation;
        private Task _loop;

        /// <summary>Report of each completed generation. Updated on the main thread.</summary>
        public IReadOnlyList<GenerationReport> History => _history;

        public int MaxGenerations => _maxGenerations;

        /// <summary>Path of the run file, or null when the run is not recorded.</summary>
        public string RunPath { get; private set; }

        public bool IsRunning => _loop != null && !_loop.IsCompleted;

        public HouseView BestHouseView => _bestHouseView;

        private void Start()
        {
            if (_config == null || _bestHouseView == null)
            {
                Debug.LogError($"{nameof(SimulationRunner)} needs a config and a house view.", this);
                enabled = false;
                return;
            }

            var house = _config.House.Clone();
            var wind = _config.Wind.Clone();
            var ga = _config.Ga.Clone();
            string metadata = new RunMetadata(house, wind, ga).ToJson();
            RunPath = _recordRun ? RunPaths.CreateNew() : null;
            int generations = _maxGenerations;

            _bestHouseView.Initialize(house, wind);
            _cancellation = new CancellationTokenSource();
            var token = _cancellation.Token;
            string path = RunPath;
            _loop = Task.Run(() => Run(house, wind, ga, metadata, path, generations, token), token);
        }

        private void Update()
        {
            Genome best;
            lock (_gate)
            {
                _history.AddRange(_pendingReports);
                _pendingReports.Clear();
                best = _pendingBest;
                _pendingBest = null;
            }

            if (best != null)
                _bestHouseView.Show(best);
        }

        private void OnDestroy()
        {
            if (_cancellation == null)
                return;

            _cancellation.Cancel();
            try
            {
                _loop.Wait();
            }
            catch (AggregateException)
            {
                // The task was canceled before it started.
            }
            _cancellation.Dispose();
        }

        private void Run(HouseSettings house, WindSettings wind, GaSettings ga, string metadata, string path, int generations, CancellationToken token)
        {
            try
            {
                using var evolution = new HouseEvolution(house, wind, ga);
                using var recorder = path != null ? new RunRecorder(path, metadata, ga.populationSize, evolution.GenomeLength) : null;

                Publish(evolution, recorder);
                while (!token.IsCancellationRequested && evolution.Generation < generations)
                {
                    evolution.Step();
                    Publish(evolution, recorder);
                }
            }
            catch (Exception exception)
            {
                Debug.LogException(exception);
            }
        }

        private void Publish(HouseEvolution evolution, RunRecorder recorder)
        {
            recorder?.Write(evolution.Generation, evolution.Population);
            lock (_gate)
            {
                _pendingReports.Add(evolution.Report);
                _pendingBest = evolution.Best.Genome;
            }
        }
    }
}
