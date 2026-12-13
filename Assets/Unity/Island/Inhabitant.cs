using UnityEngine;
using UnityEngine.AI;

namespace Evolve.Unity
{
    /// <summary>
    /// A person on the island. It cuts trees until it has the wood for its house, then it harvests apples.
    /// </summary>
    [RequireComponent(typeof(NavMeshAgent))]
    public sealed class Inhabitant : MonoBehaviour
    {
        private const float ReachDistance = 1.5f;

        private IslandSimulation _island;
        private NavMeshAgent _agent;
        private AppleTree _target;
        private float _woodNeeded;

        public Individual Individual { get; private set; }

        /// <summary>The house of the genome. It stays hidden until the end of the year.</summary>
        public HouseView House { get; private set; }

        /// <summary>Wood, in m³.</summary>
        public float Wood { get; private set; }

        public int Apples { get; private set; }

        public void Initialize(IslandSimulation island, Individual individual, HouseView house)
        {
            _island = island;
            Individual = individual;
            House = house;
            _woodNeeded = house.House.WallVolume;
        }

        private void Awake()
        {
            _agent = GetComponent<NavMeshAgent>();
        }

        private void Update()
        {
            bool needsWood = Wood < _woodNeeded;
            if (_target == null)
            {
                _target = _island.ReserveTree(transform.position, needsWood, this);
                if (_target != null)
                    _agent.SetDestination(_target.transform.position);
                return;
            }

            if (_agent.pathPending || _agent.remainingDistance > ReachDistance)
                return;

            if (needsWood)
            {
                _target.CutDown();
                Wood += _island.Settings.woodPerTree;
            }
            else
            {
                _target.Harvest(_island.Day);
                Apples += _island.Settings.applesPerHarvest;
            }
            _target.Worker = null;
            _target = null;
        }
    }
}
