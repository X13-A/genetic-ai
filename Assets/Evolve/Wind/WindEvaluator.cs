using System;
using System.Collections.Generic;
using Evolve.Core;
using Unity.Mathematics;

namespace Evolve.Wind
{
    /// <summary>Finds the lowest wind speed that makes a structure fail.</summary>
    /// <remarks>
    /// Each face gets the static pressure p = q · Cp, with q = ½ρv². With several wind directions,
    /// the result is the worst direction.
    /// </remarks>
    public sealed class WindEvaluator
    {
        // Faces that point down and are lower than this many voxels are in contact with the ground.
        private const float GroundContactBand = 1f;

        private readonly WindSettings _settings;
        private readonly float3[] _directions;

        public WindEvaluator(WindSettings settings)
        {
            _settings = settings ?? throw new ArgumentNullException(nameof(settings));

            int count = settings.omnidirectional ? math.max(1, settings.directionCount) : 1;
            _directions = new float3[count];
            for (int i = 0; i < count; i++)
            {
                float angle = math.radians(settings.directionDegrees + 360f * i / count);
                _directions[i] = new float3(math.cos(angle), 0f, math.sin(angle));
            }
        }

        /// <summary>Unit vectors that point where the tested winds blow to.</summary>
        public IReadOnlyList<float3> Directions => _directions;

        /// <summary>Tests the structure against the wind.</summary>
        /// <param name="facePressure">
        /// If not null, receives the pressure coefficient of each triangle for the critical direction. Ground contact faces get 0.
        /// </param>
        public WindResult Evaluate(Structure structure, List<float> facePressure = null)
        {
            facePressure?.Clear();
            if (structure.IsEmpty)
                return new WindResult(0f, FailureMode.None, _directions[0]);

            bool singleDirection = _directions.Length == 1;
            float criticalPressure = float.PositiveInfinity;
            var mode = FailureMode.None;
            int worst = 0;
            for (int i = 0; i < _directions.Length; i++)
            {
                float pressure = CriticalPressure(structure, _directions[i], singleDirection ? facePressure : null, out var candidate);
                if (pressure >= criticalPressure)
                    continue;
                criticalPressure = pressure;
                mode = candidate;
                worst = i;
            }

            if (facePressure != null && !singleDirection)
                CriticalPressure(structure, _directions[worst], facePressure, out _);

            float speed = math.sqrt(2f * criticalPressure / _settings.airDensity);
            return new WindResult(math.min(speed, _settings.maxWindSpeed), mode, _directions[worst]);
        }

        /// <summary>Returns the lowest dynamic pressure, in Pa, that makes the structure fail in one wind direction.</summary>
        private float CriticalPressure(Structure structure, float3 direction, List<float> facePressure, out FailureMode mode)
        {
            // Resultant force and torque about the origin, for a dynamic pressure of 1 Pa.
            var force = float3.zero;
            var torque = float3.zero;
            var vertices = structure.Vertices;
            var triangles = structure.Triangles;
            float groundBand = GroundContactBand * structure.Occupancy.VoxelSize;

            for (int t = 0; t < triangles.Count; t += 3)
            {
                float3 a = vertices[triangles[t]];
                float3 b = vertices[triangles[t + 1]];
                float3 c = vertices[triangles[t + 2]];
                float3 areaVector = 0.5f * math.cross(b - a, c - a);
                float area = math.length(areaVector);
                float3 centroid = (a + b + c) / 3f;

                if (area <= 0f)
                {
                    facePressure?.Add(0f);
                    continue;
                }

                float3 normal = areaVector / area;
                if (normal.y < -0.5f && centroid.y < groundBand)
                {
                    facePressure?.Add(0f);
                    continue;
                }

                float cp = PressureCoefficient(structure.Occupancy, direction, normal, centroid);
                facePressure?.Add(cp);

                float3 faceForce = -cp * area * normal;
                force += faceForce;
                torque += math.cross(centroid, faceForce);
            }

            float weight = structure.Mass * _settings.gravity;
            float critical = float.PositiveInfinity;
            mode = FailureMode.None;
            Consider(SlidingPressure(force, weight, _settings.friction), FailureMode.Sliding, ref critical, ref mode);
            Consider(UpliftPressure(force, weight), FailureMode.Uplift, ref critical, ref mode);
            Consider(OverturningPressure(structure, force, torque, weight), FailureMode.Overturning, ref critical, ref mode);
            return critical;
        }

        /// <summary>Returns the pressure coefficient of a face.</summary>
        private float PressureCoefficient(VoxelGrid occupancy, float3 direction, float3 normal, float3 centroid)
        {
            float exposure = math.dot(normal, -direction);
            bool windward = exposure > 0f && !IsShadowed(occupancy, direction, normal, centroid);
            float target = windward ? _settings.windwardCp : _settings.leewardCp;
            return math.lerp(_settings.crosswindCp, target, exposure * exposure);
        }

        /// <summary>Returns true if another part of the structure protects the face from the wind.</summary>
        private static bool IsShadowed(VoxelGrid occupancy, float3 direction, float3 normal, float3 centroid)
        {
            // Start one voxel out, so that the ray does not hit the wall of the face.
            float3 start = centroid + normal * occupancy.VoxelSize;
            return VoxelRaycast.Hits(occupancy, start, -direction);
        }

        /// <summary>Returns the lowest dynamic pressure that makes the structure slide on the ground.</summary>
        /// <param name="force">Wind force for a dynamic pressure of 1 Pa. Positive Y is up.</param>
        /// <remarks>Upward wind force decreases the friction: the structure slides when q·|Fh| > μ(W - q·Fy).</remarks>
        internal static float SlidingPressure(float3 force, float weight, float friction)
        {
            float horizontal = math.length(force.xz);
            float denominator = horizontal + friction * force.y;
            return denominator > 0f ? friction * weight / denominator : float.PositiveInfinity;
        }

        /// <summary>Returns the lowest dynamic pressure that lifts the structure off the ground.</summary>
        /// <param name="force">Wind force for a dynamic pressure of 1 Pa. Positive Y is up.</param>
        /// <remarks>The structure lifts off when q·Fy > W.</remarks>
        internal static float UpliftPressure(float3 force, float weight)
        {
            return force.y > 0f ? weight / force.y : float.PositiveInfinity;
        }

        /// <summary>Returns the lowest dynamic pressure that tips the structure over.</summary>
        private static float OverturningPressure(Structure structure, float3 force, float3 torque, float weight)
        {
            var hull = structure.Footprint;
            if (hull.Count < 3)
                return 0f;

            var center = float2.zero;
            foreach (var point in hull)
                center += point;
            center /= hull.Count;

            var up = new float3(0f, 1f, 0f);
            var gravity = new float3(0f, -weight, 0f);
            float critical = float.PositiveInfinity;

            for (int i = 0; i < hull.Count; i++)
            {
                float2 a = hull[i];
                float2 edge = hull[(i + 1) % hull.Count] - a;
                float2 outward = math.normalize(new float2(edge.y, -edge.x));
                if (math.dot(outward, a - center) < 0f)
                    outward = -outward;

                var pivot = new float3(a.x, 0f, a.y);
                float3 axis = math.cross(up, new float3(outward.x, 0f, outward.y));
                float windMoment = math.dot(torque - math.cross(pivot, force), axis);
                float gravityMoment = math.dot(math.cross(structure.CenterOfMass - pivot, gravity), axis);

                if (gravityMoment >= 0f)
                    return 0f;
                if (windMoment > 0f)
                    critical = math.min(critical, -gravityMoment / windMoment);
            }
            return critical;
        }

        private static void Consider(float pressure, FailureMode candidate, ref float critical, ref FailureMode mode)
        {
            if (pressure >= critical)
                return;
            critical = pressure;
            mode = candidate;
        }
    }
}
