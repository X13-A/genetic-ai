using Unity.Mathematics;

namespace Evolve.Wind
{
    public readonly struct WindResult
    {
        public WindResult(float criticalSpeed, FailureMode failureMode, float3 direction)
        {
            CriticalSpeed = criticalSpeed;
            FailureMode = failureMode;
            Direction = direction;
        }

        /// <summary>Lowest wind speed that makes the structure fail, in m/s.</summary>
        public float CriticalSpeed { get; }

        public FailureMode FailureMode { get; }

        /// <summary>Unit vector that points where the critical wind blows to.</summary>
        public float3 Direction { get; }
    }
}
