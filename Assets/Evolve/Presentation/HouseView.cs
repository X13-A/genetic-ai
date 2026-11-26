using System;
using System.Collections.Generic;
using Evolve.Core;
using Evolve.Housing;
using Evolve.Wind;
using Unity.Mathematics;
using UnityEngine;
using UnityEngine.Rendering;

namespace Evolve.Presentation
{
    /// <summary>Shows the house of a genome. The color of each face shows the wind pressure on it.</summary>
    [RequireComponent(typeof(MeshFilter), typeof(MeshRenderer))]
    public sealed class HouseView : MonoBehaviour
    {
        [SerializeField] private Color _windwardColor = new Color(0.86f, 0.32f, 0.24f);
        [SerializeField] private Color _neutralColor = new Color(0.92f, 0.9f, 0.86f);
        [SerializeField] private Color _suctionColor = new Color(0.24f, 0.45f, 0.86f);

        [Tooltip("Absolute pressure coefficient that gets the full windward or suction color.")]
        [SerializeField, Min(0.01f)] private float _pressureRange = 1f;

        private readonly List<float> _facePressure = new List<float>();
        private readonly List<Vector3> _meshVertices = new List<Vector3>();
        private readonly List<Color> _meshColors = new List<Color>();
        private readonly List<int> _meshTriangles = new List<int>();

        private HouseBuilder _builder;
        private WindEvaluator _windEvaluator;
        private Mesh _mesh;

        public House House { get; private set; }

        public WindResult Wind { get; private set; }

        public bool IsInitialized => _builder != null;

        /// <summary>Maximum wall volume, in m³.</summary>
        public float MaterialBudget { get; private set; }

        public void Initialize(HouseSettings houseSettings, WindSettings windSettings)
        {
            MaterialBudget = houseSettings.materialBudget;
            _builder = new HouseBuilder(houseSettings);
            _windEvaluator = new WindEvaluator(windSettings);
            House = _builder.CreateHouse();
        }

        public void Show(Genome genome)
        {
            if (!IsInitialized)
                throw new InvalidOperationException($"Call {nameof(Initialize)} before {nameof(Show)}.");

            _builder.Build(genome, House);
            Wind = _windEvaluator.Evaluate(House.Structure, _facePressure);
            UpdateMesh();
        }

        private void Awake()
        {
            _mesh = new Mesh { name = "House", indexFormat = IndexFormat.UInt32 };
            _mesh.MarkDynamic();
            GetComponent<MeshFilter>().sharedMesh = _mesh;
        }

        private void OnDestroy()
        {
            Destroy(_mesh);
        }

        /// <summary>Copies the house surface to the mesh, with the pressure color of each face.</summary>
        /// <remarks>Vertices are not shared, thus each face has a flat normal and a flat color.</remarks>
        private void UpdateMesh()
        {
            _meshVertices.Clear();
            _meshColors.Clear();
            _meshTriangles.Clear();

            var vertices = House.Structure.Vertices;
            var triangles = House.Structure.Triangles;
            for (int i = 0; i < triangles.Count; i++)
            {
                _meshVertices.Add(vertices[triangles[i]]);
                _meshColors.Add(PressureColor(_facePressure[i / 3]));
                _meshTriangles.Add(i);
            }

            _mesh.Clear();
            _mesh.SetVertices(_meshVertices);
            _mesh.SetColors(_meshColors);
            _mesh.SetTriangles(_meshTriangles, 0);
            _mesh.RecalculateNormals();
            _mesh.RecalculateBounds();
        }

        private Color PressureColor(float cp)
        {
            float t = Mathf.Clamp01(Mathf.Abs(cp) / _pressureRange);
            return Color.Lerp(_neutralColor, cp > 0f ? _windwardColor : _suctionColor, t);
        }

        private void OnDrawGizmosSelected()
        {
            if (House == null || House.ShellVoxelCount == 0)
                return;

            Gizmos.matrix = transform.localToWorldMatrix;
            var structure = House.Structure;

            Gizmos.color = Color.yellow;
            Gizmos.DrawSphere(structure.CenterOfMass, 0.15f);

            Gizmos.color = Color.green;
            var footprint = structure.Footprint;
            for (int i = 0; i < footprint.Count; i++)
            {
                float2 a = footprint[i];
                float2 b = footprint[(i + 1) % footprint.Count];
                Gizmos.DrawLine(new Vector3(a.x, 0.02f, a.y), new Vector3(b.x, 0.02f, b.y));
            }

            Gizmos.color = Color.cyan;
            Vector3 direction = (Vector3)Wind.Direction;
            Vector3 head = -direction * (0.5f * House.Resolution * House.VoxelSize);
            Vector3 tail = head - direction * 2f;
            Gizmos.DrawLine(tail, head);
            Gizmos.DrawSphere(head, 0.1f);
        }
    }
}
