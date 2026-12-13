using UnityEngine;

namespace Evolve.Unity
{
    /// <summary>A tree gives apples when an inhabitant harvests it, and wood when an inhabitant cuts it down.</summary>
    public sealed class AppleTree : MonoBehaviour
    {
        private const int NeverHarvested = int.MinValue / 2;

        private int _harvestDay = NeverHarvested;

        /// <summary>The inhabitant that walks to this tree, or null.</summary>
        public Inhabitant Worker { get; set; }

        public bool IsStanding => gameObject.activeSelf;

        public bool HasApples(int day, int regrowDays) => IsStanding && day - _harvestDay >= regrowDays;

        public void Harvest(int day) => _harvestDay = day;

        public void CutDown() => gameObject.SetActive(false);

        /// <summary>Puts the tree back for a new year, with apples.</summary>
        public void Regrow()
        {
            gameObject.SetActive(true);
            _harvestDay = NeverHarvested;
            Worker = null;
        }
    }
}
