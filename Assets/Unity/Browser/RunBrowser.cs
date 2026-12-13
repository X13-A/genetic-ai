using System.IO;
using UnityEngine;
using UnityEngine.InputSystem;

namespace Evolve.Unity
{
    /// <summary>Shows the houses of a run file, one generation at a time. The run can still be in progress.</summary>
    /// <remarks>
    /// Left / Right: generation (Shift: 10). Up / Down: rank. G: grid of the best houses.
    /// </remarks>
    public sealed class RunBrowser : MonoBehaviour
    {
        private const int FastStep = 10;

        [Tooltip("Run file to open, relative to Assets/Runs. When empty, the browser opens the most recent run.")]
        [SerializeField] private string _runPath;
        [SerializeField] private HouseView _viewPrefab;
        [SerializeField, Min(1)] private int _gridColumns = 4;
        [SerializeField, Min(1)] private int _gridRows = 3;
        [SerializeField, Min(1f)] private float _gridSpacing = 11f;

        [Tooltip("Moves the main camera so that the shown houses fill the view.")]
        [SerializeField] private bool _frameCamera = true;
        [SerializeField, Range(5f, 85f)] private float _cameraPitch = 30f;
        [Tooltip("Rotation around the vertical axis. With the default wind (+X), 45° shows the windward side.")]
        [SerializeField, Range(-180f, 180f)] private float _cameraYaw = 45f;
        [Tooltip("Camera rotation for each pixel of mouse movement, in degrees.")]
        [SerializeField, Min(0.01f)] private float _orbitSpeed = 0.3f;

        private RunReader _reader;
        private Individual[] _individuals;
        private HouseView[] _views;
        private string _runName;
        private int _generationIndex;
        private int _generationNumber;
        private int _rank;
        private bool _gridMode;
        private float _zoom = 1f;

        private int PageSize => _gridMode ? _views.Length : 1;

        private void Start()
        {
            if (_viewPrefab == null)
            {
                Debug.LogError($"{nameof(RunBrowser)} needs a house view prefab.", this);
                enabled = false;
                return;
            }

            string path = string.IsNullOrEmpty(_runPath) ? RunPaths.FindLatest() : Path.Combine(RunPaths.Directory, _runPath);
            if (path == null || !File.Exists(path))
            {
                Debug.LogError($"No run file found. Path: '{path ?? RunPaths.Directory}'.", this);
                enabled = false;
                return;
            }

            _reader = new RunReader(path);
            _runName = Path.GetFileName(path);
            var metadata = RunMetadata.FromJson(_reader.Metadata);

            _views = new HouseView[_gridColumns * _gridRows];
            for (int i = 0; i < _views.Length; i++)
            {
                _views[i] = Instantiate(_viewPrefab, transform);
                _views[i].name = $"House {i}";
                _views[i].Initialize(metadata.house, metadata.wind);
            }

            LoadGeneration(_reader.GenerationCount - 1);
            FrameCamera();
        }

        private void OnDestroy()
        {
            _reader?.Dispose();
        }

        private void Update()
        {
            var keyboard = Keyboard.current;
            if (_reader == null)
                return;

            // The run file can be empty when the simulation has just started.
            if (_individuals == null)
            {
                LoadGeneration(_reader.GenerationCount - 1);
                return;
            }

            Orbit();
            if (keyboard == null)
                return;

            int step = keyboard.shiftKey.isPressed ? FastStep : 1;
            if (keyboard.rightArrowKey.wasPressedThisFrame) LoadGeneration(_generationIndex + step);
            if (keyboard.leftArrowKey.wasPressedThisFrame) LoadGeneration(_generationIndex - step);
            if (keyboard.downArrowKey.wasPressedThisFrame) SetRank(_rank + PageSize);
            if (keyboard.upArrowKey.wasPressedThisFrame) SetRank(_rank - PageSize);
            if (keyboard.gKey.wasPressedThisFrame)
            {
                _gridMode = !_gridMode;
                SetRank(_gridMode ? 0 : _rank);
                FrameCamera();
            }
        }

        /// <summary>Turns the camera around the houses when the mouse drags, and zooms with the mouse wheel.</summary>
        private void Orbit()
        {
            var mouse = Mouse.current;
            if (mouse == null)
                return;

            Vector2 drag = mouse.leftButton.isPressed || mouse.rightButton.isPressed ? mouse.delta.ReadValue() : Vector2.zero;
            float scroll = mouse.scroll.ReadValue().y;
            if (drag == Vector2.zero && scroll == 0f)
                return;

            _cameraYaw = Mathf.Repeat(_cameraYaw + drag.x * _orbitSpeed + 180f, 360f) - 180f;
            _cameraPitch = Mathf.Clamp(_cameraPitch - drag.y * _orbitSpeed, 5f, 85f);
            if (scroll != 0f)
                _zoom = Mathf.Clamp(_zoom * (scroll > 0f ? 0.9f : 1.1f), 0.2f, 5f);
            FrameCamera();
        }

        /// <summary>Moves the main camera so that all the shown houses are in the view.</summary>
        private void FrameCamera()
        {
            var camera = Camera.main;
            if (!_frameCamera || camera == null)
                return;

            float houseSize = _views[0].House.Resolution * _views[0].House.VoxelSize;
            float width = _gridMode ? _gridColumns * _gridSpacing : houseSize;
            float depth = _gridMode ? _gridRows * _gridSpacing : houseSize;
            float radius = 0.5f * Mathf.Sqrt(width * width + depth * depth + houseSize * houseSize);
            Vector3 center = transform.position + new Vector3(0f, 0.25f * houseSize, 0f);

            float verticalHalfAngle = 0.5f * camera.fieldOfView * Mathf.Deg2Rad;
            float horizontalHalfAngle = Mathf.Atan(Mathf.Tan(verticalHalfAngle) * camera.aspect);
            float distance = _zoom * radius / Mathf.Sin(Mathf.Min(verticalHalfAngle, horizontalHalfAngle));

            var rotation = Quaternion.Euler(_cameraPitch, _cameraYaw, 0f);
            camera.transform.SetPositionAndRotation(center - rotation * Vector3.forward * distance, rotation);
        }

        private void LoadGeneration(int index)
        {
            int count = _reader.GenerationCount;
            if (count == 0)
                return;

            _generationIndex = Mathf.Clamp(index, 0, count - 1);
            _individuals = _reader.ReadGeneration(_generationIndex, out _generationNumber);
            SetRank(_rank);
        }

        private void SetRank(int value)
        {
            _rank = Mathf.Clamp(value, 0, _individuals.Length - 1);
            if (_gridMode)
                _rank -= _rank % _views.Length;

            for (int i = 0; i < _views.Length; i++)
            {
                int shown = _rank + i;
                bool visible = i < PageSize && shown < _individuals.Length;
                _views[i].gameObject.SetActive(visible);
                if (!visible)
                    continue;

                _views[i].transform.localPosition = _gridMode ? GridPosition(i) : Vector3.zero;
                _views[i].Show(_individuals[shown].Genome);
            }
        }

        /// <summary>Returns the position of a house in the grid view, relative to the browser.</summary>
        private Vector3 GridPosition(int index)
        {
            float column = index % _gridColumns - 0.5f * (_gridColumns - 1);
            float row = index / _gridColumns - 0.5f * (_gridRows - 1);
            return new Vector3(column * _gridSpacing, 0f, -row * _gridSpacing);
        }

        private void OnGUI()
        {
            if (_individuals == null)
                return;

            var view = _views[0];
            int lastRank = _individuals.Length - 1;
            string header =
                $"{_runName}\n" +
                $"Generation {_generationNumber} / {_reader.GenerationCount - 1}\n" +
                (_gridMode
                    ? $"Ranks {_rank} to {Mathf.Min(_rank + PageSize - 1, lastRank)} / {lastRank}"
                    : $"Rank {_rank} / {lastRank}: fitness {_individuals[_rank].Fitness:F1} m/s\n{HouseSummary.Describe(view)}") +
                "\n←/→ generation (Shift: ×10)   ↑/↓ rank   G grid\nDrag: turn the camera   Wheel: zoom";

            GUI.Box(new Rect(6f, 6f, 520f, 114f), GUIContent.none);
            GUI.Label(new Rect(10f, 10f, 510f, 112f), header);

            if (_gridMode)
                DrawGridLabels();
        }

        private void DrawGridLabels()
        {
            var camera = Camera.main;
            if (camera == null)
                return;

            for (int i = 0; i < _views.Length; i++)
            {
                if (!_views[i].gameObject.activeSelf)
                    continue;

                Vector3 screen = camera.WorldToScreenPoint(_views[i].transform.position);
                if (screen.z <= 0f)
                    continue;

                float fitness = _individuals[_rank + i].Fitness;
                GUI.Label(new Rect(screen.x - 40f, Screen.height - screen.y + 4f, 120f, 20f), $"#{_rank + i}  {fitness:F1} m/s");
            }
        }
    }
}
