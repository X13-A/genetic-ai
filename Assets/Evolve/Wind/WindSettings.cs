using System;

namespace Evolve.Wind
{
    [Serializable]
    public sealed class WindSettings
    {
        /// <summary>Direction the wind blows toward, around the vertical axis. 0° is +X, 90° is +Z.</summary>
        public float directionDegrees;

        /// <summary>
        /// Tests each structure against several evenly spaced wind directions, starting at <see cref="directionDegrees"/>,
        /// and keeps the worst result.
        /// </summary>
        public bool omnidirectional;

        /// <summary>Number of wind directions when <see cref="omnidirectional"/> is on.</summary>
        public int directionCount = 16;

        /// <summary>Air density, in kg/m³.</summary>
        public float airDensity = 1.225f;

        /// <summary>Static friction coefficient between the structure and the ground.</summary>
        public float friction = 0.6f;

        /// <summary>Pressure coefficient on an exposed face that points into the wind.</summary>
        public float windwardCp = 0.8f;

        /// <summary>Pressure coefficient on a face parallel to the wind (side walls, flat roofs).</summary>
        public float crosswindCp = -0.7f;

        /// <summary>Pressure coefficient on a face that points away from the wind, or that is shadowed.</summary>
        public float leewardCp = -0.3f;

        /// <summary>Upper limit of the calculated critical wind speed, in m/s. It only keeps the values finite.</summary>
        public float maxWindSpeed = 500f;

        /// <summary>Gravitational acceleration, in m/s².</summary>
        public float gravity = 9.81f;

        public WindSettings Clone() => (WindSettings)MemberwiseClone();
    }
}
