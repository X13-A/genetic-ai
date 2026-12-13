using System.Collections;
using System.Collections.Generic;
using Unity.Mathematics;
using UnityEngine;
using UnityEngine.AI;

namespace Evolve.Unity
{
    /// <summary>Evolves the houses of the island people.</summary>
    /// <remarks>
    /// Each generation lives for one year and collects wood and apples. At the end of the year, each inhabitant builds
    /// the house of its genome where it stands. Then a storm tests the houses, and the best houses breed.
    /// </remarks>
    public sealed class IslandSimulation : MonoBehaviour
    {
        private const float SpawnRadius = 5f;
        private const float RayHeight = 50f;

        [SerializeField] private SimulationConfig _config;
        [SerializeField] private IslandSettings _settings = new IslandSettings();
        [SerializeField] private Inhabitant _inhabitantPrefab;
        [SerializeField] private HouseView _housePrefab;
        [SerializeField] private bool _recordRun = true;

        private readonly List<Inhabitant> _inhabitants = new List<Inhabitant>();
        private HouseSettings _house;
        private WindSettings _wind;
        private AppleTree[] _trees;
        private GeneticAlgorithm _algorithm;
        private RunRecorder _recorder;

        public IslandSettings Settings => _settings;

        public int Day { get; private set; }

        /// <summary>Finds the nearest free tree and reserves it for <paramref name="worker"/>. Returns null if no tree is free.</summary>
        /// <param name="forWood">If false, the tree must have apples.</param>
        public AppleTree ReserveTree(Vector3 position, bool forWood, Inhabitant worker)
        {
            AppleTree nearest = null;
            float nearestDistance = float.MaxValue;
            foreach (var tree in _trees)
            {
                if (!tree.IsStanding || tree.Worker != null)
                    continue;
                if (!forWood && !tree.HasApples(Day, _settings.appleRegrowDays))
                    continue;

                float distance = (tree.transform.position - position).sqrMagnitude;
                if (distance >= nearestDistance)
                    continue;
                nearest = tree;
                nearestDistance = distance;
            }

            if (nearest != null)
                nearest.Worker = worker;
            return nearest;
        }

        private IEnumerator Start()
        {
            _trees = FindObjectsByType<AppleTree>(FindObjectsSortMode.None);
            if (_config == null || _inhabitantPrefab == null || _housePrefab == null || _trees.Length == 0)
            {
                Debug.LogError($"{nameof(IslandSimulation)} needs a config, the two prefabs, and apple trees in the scene.", this);
                enabled = false;
                yield break;
            }

            _house = _config.House.Clone();
            _wind = _config.Wind.Clone();
            _algorithm = new GeneticAlgorithm(_config.Ga, _house);
            if (_recordRun)
            {
                string metadata = new RunMetadata(_house, _wind, _config.Ga).ToJson();
                _recorder = new RunRecorder(RunPaths.CreateNew(), metadata, _config.Ga.populationSize, _house.GenomeLength);
            }

            while (true)
            {
                Spawn();
                for (Day = 0; Day < _settings.daysPerYear; Day++)
                    yield return new WaitForSeconds(_settings.secondsPerDay);

                foreach (var inhabitant in _inhabitants)
                    BuildHouse(inhabitant);
                _algorithm.Rank();
                _recorder?.Write(_algorithm.Generation, _algorithm.Population);
                yield return new WaitForSeconds(_settings.stormSeconds);

                Clear();
                _algorithm.Step();
            }
        }

        private void OnDestroy()
        {
            _recorder?.Dispose();
        }

        private void Spawn()
        {
            foreach (var individual in _algorithm.Population)
            {
                var house = Instantiate(_housePrefab, transform);
                house.Initialize(_house, _wind);
                house.Show(individual.Genome);
                house.gameObject.SetActive(false);

                var inhabitant = Instantiate(_inhabitantPrefab, RandomSpawnPoint(), Quaternion.identity, transform);
                inhabitant.Initialize(this, individual, house);
                _inhabitants.Add(inhabitant);
            }
        }

        /// <summary>Returns a random point of the navigation mesh, near a random tree.</summary>
        private Vector3 RandomSpawnPoint()
        {
            Vector3 tree = _trees[UnityEngine.Random.Range(0, _trees.Length)].transform.position;
            Vector3 point = tree + UnityEngine.Random.insideUnitSphere * SpawnRadius;
            return NavMesh.SamplePosition(point, out var hit, 2f * SpawnRadius, NavMesh.AllAreas) ? hit.position : tree;
        }

        /// <summary>Puts the house of the inhabitant on the ground where the inhabitant stands, and evaluates it.</summary>
        private void BuildHouse(Inhabitant inhabitant)
        {
            var view = inhabitant.House;
            Vector3 position = inhabitant.transform.position;
            inhabitant.gameObject.SetActive(false);
            view.gameObject.SetActive(true);

            // The lowest part of the house touches the highest ground point under the footprint. No part goes into the ground.
            float ground = GroundHeight(position, float2.zero);
            foreach (float2 corner in view.House.Structure.Footprint)
                ground = Mathf.Max(ground, GroundHeight(position, corner));
            if (float.IsNegativeInfinity(ground))
                ground = position.y;
            view.transform.position = new Vector3(position.x, ground, position.z);

            float efficiency = 1f + _settings.appleBonus * inhabitant.Apples / (inhabitant.Apples + _settings.appleReference);
            float exposure = 1f + _settings.windGainPerMeter * Mathf.Max(0f, ground - _settings.seaLevel);
            inhabitant.Individual.Wind = view.Wind;
            inhabitant.Individual.Fitness = FitnessFunction.Score(view.House, view.Wind, _house, inhabitant.Wood, efficiency) / exposure;
        }

        /// <summary>Returns the height of the ground below a point, or negative infinity if there is no ground.</summary>
        private float GroundHeight(Vector3 position, float2 offset)
        {
            var origin = new Vector3(position.x + offset.x, position.y + RayHeight, position.z + offset.y);
            return Physics.Raycast(origin, Vector3.down, out var hit, 2f * RayHeight, _settings.groundMask)
                ? hit.point.y
                : float.NegativeInfinity;
        }

        private void Clear()
        {
            foreach (var inhabitant in _inhabitants)
            {
                Destroy(inhabitant.House.gameObject);
                Destroy(inhabitant.gameObject);
            }
            _inhabitants.Clear();

            foreach (var tree in _trees)
                tree.Regrow();
        }

        private void OnGUI()
        {
            if (_algorithm == null)
                return;

            var stats = _algorithm.Stats;
            string text =
                $"Generation {_algorithm.Generation}, day {Day} / {_settings.daysPerYear}\n" +
                $"Last storm: best {stats.BestFitness:F1} m/s, mean {stats.MeanFitness:F1} m/s";
            GUI.Box(new Rect(6f, 6f, 360f, 44f), GUIContent.none);
            GUI.Label(new Rect(10f, 10f, 350f, 40f), text);
        }
    }
}
