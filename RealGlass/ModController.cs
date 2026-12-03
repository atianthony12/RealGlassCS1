using ColossalFramework;
using ColossalFramework.Globalization;
using ColossalFramework.UI;
using RealGlass.Glass;
using RealGlass.UI;
using UnityEngine;

namespace RealGlass
{
    /// <summary>
    /// One per loaded city: watches the panel's key, owns the panel and its button, and starts
    /// the glass renderer (<see cref="GlassController"/>) on the same GameObject.
    /// </summary>
    /// <remarks>
    /// In the asset editor the mod is the creator's (<see cref="PerAsset.CreatorAsset"/>): its key and
    /// button open the creator window (<see cref="CreatorPanel"/>) instead of the F8 panel, and there is
    /// no building picker, no building window and no water of ours -- the glass and the rooms of the
    /// building being made, and the vehicles' glass.
    /// </remarks>
    public class ModController : MonoBehaviour
    {
        public static ModController Instance { get; private set; }

        /// <summary>The panel the key and the button open: the F8 panel, or the creator window in the asset editor.</summary>
        private UIPanel _panel;
        private AssetPanel _assetPanel;
        private PropPanel _propPanel;
        private ModButton _hudButton;
        private bool _hotkeyWasDown;
        private bool _pickerKeyWasDown;

        /// <summary>
        /// Opens the building window on the picked asset (a building was picked). Safe with no
        /// window: the pick stands.
        /// </summary>
        public static void ShowAssetWindow()
        {
            ModController c = Instance;
            if (c == null || c._assetPanel == null)
                return;

            // The prop window open on another building's props (its Props button) closes: those props
            // are not this building's (the author's call, 2026-11-14). The same building picked again
            // keeps it.
            if (c._propPanel != null && c._propPanel.isVisible && PerAsset.PropSelection.Building != null &&
                PerAsset.PropSelection.Building != PerAsset.AssetSelection.Info)
            {
                c._propPanel.Hide();
                PerAsset.PropSelection.Clear();
            }

            c._assetPanel.Show();
            c._assetPanel.BringToFront();
            AssetPanel.RefreshOpenPanel();
        }

        /// <summary>The prop window is open on a building's props list (its Props button).</summary>
        public static bool PropWindowListing
        {
            get
            {
                ModController c = Instance;
                return c != null && c._propPanel != null && c._propPanel.isVisible && PerAsset.PropSelection.Building != null;
            }
        }

        /// <summary>Opens the prop window on the props picked (a prop, or a building's props). Safe with no window.</summary>
        public static void ShowPropWindow()
        {
            ModController c = Instance;
            if (c == null || c._propPanel == null)
                return;

            c._propPanel.Show();
            c._propPanel.BringToFront();
            PropPanel.RefreshOpenPanel();
        }

        private BrushPanel _brushPanel;

        /// <summary>The F8 panel was open when the shore brush came out, and was put away for it.</summary>
        private bool _panelAwayForBrush;

        /// <summary>
        /// The shore brush is out (Water.ShorePaintTool): the F8 panel steps aside and the brush window
        /// opens where it stood (the author's call, 2026-11-13). Safe with no controller.
        /// </summary>
        public static void ShoreBrushStarted()
        {
            ModController c = Instance;
            if (c == null)
                return;

            try
            {
                Vector3? at = null;
                if (c._panel != null && c._panel.isVisible)
                {
                    at = c._panel.relativePosition;
                    c._panelAwayForBrush = true;
                    c._panel.Hide();
                }

                if (c._brushPanel != null)
                    Destroy(c._brushPanel.gameObject);
                c._brushPanel = UIView.GetAView().AddUIComponent(typeof(BrushPanel)) as BrushPanel;
                if (c._brushPanel != null)
                {
                    c._brushPanel.InitialPosition = at;
                    c._brushPanel.BringToFront();
                }
            }
            catch (System.Exception e)
            {
                Log.Error("water: could not open the shore brush window", e);
            }
        }

        /// <summary>The shore brush is put away: its window goes, the F8 panel comes back if the brush put it away.</summary>
        public static void ShoreBrushEnded()
        {
            ModController c = Instance;
            if (c == null)
                return;

            try
            {
                if (c._brushPanel != null)
                {
                    Destroy(c._brushPanel.gameObject);
                    c._brushPanel = null;
                }

                if (c._panelAwayForBrush && c._panel != null)
                {
                    c._panel.Show();
                    c._panel.BringToFront();
                }
            }
            catch (System.Exception e)
            {
                Log.Error("water: could not close the shore brush window", e);
            }

            c._panelAwayForBrush = false;
        }

        /// <summary>Rebuilds the button after the Unified UI preference changes.</summary>
        public static void RefreshButton()
        {
            if (Instance != null)
                Instance.BuildButton();
        }

        /// <summary>
        /// Rebuilds the in-game panel: its words are fixed when it is built, so a change of
        /// language builds it again. Safe with no city loaded -- the language lives on the options
        /// page, which is reachable from the main menu.
        /// </summary>
        public static void RebuildPanel()
        {
            if (Instance != null)
                Instance.CreatePanel();
        }

        private void Awake()
        {
            Instance = this;
        }

        private void Start()
        {
            Settings.Init();
            Log.ReportLevel();
            SystemReport.Write();
            SettingsCatalog.LogLayout();
            FrameSpikes.Begin();

            CreatePanel();

            // The panel's words are fixed when it is built; when the game's language changes and
            // ours follows it, build it again. (A static event: removed in OnDestroy.)
            LocaleManager.eventLocaleChanged += OnLocaleChanged;

            gameObject.AddComponent<GlassController>();

            PerAsset.AssetSelection.Clear();
            PerAsset.PropSelection.Clear();
            if (!PerAsset.CreatorAsset.InEditor)
            {
                // The Water tab (the map's water; on by default, apart from the glass).
                gameObject.AddComponent<Water.WaterController>();

                // The building picker of the building window (each asset's own glass).
                PerAsset.AssetPicker.Create();
            }

            BuildButton();
        }

        /// <summary>
        /// Creates the panel, replacing the one that exists. The replacement opens where the old
        /// one stood and stays open if it was: from the player's side the words change, nothing
        /// else.
        /// </summary>
        private void CreatePanel()
        {
            bool wasVisible = false;
            Vector3? position = null;

            if (_panel != null)
            {
                wasVisible = _panel.isVisible;
                position = _panel.relativePosition;
                _panel.eventVisibilityChanged -= OnPanelVisibilityChanged;
                Destroy(_panel.gameObject);
            }

            if (PerAsset.CreatorAsset.InEditor)
            {
                var creator = UIView.GetAView().AddUIComponent(typeof(CreatorPanel)) as CreatorPanel;
                if (creator != null)
                    creator.InitialPosition = position;
                _panel = creator;
            }
            else
            {
                var glass = UIView.GetAView().AddUIComponent(typeof(GlassPanel)) as GlassPanel;
                if (glass != null)
                    glass.InitialPosition = position;
                _panel = glass;
            }

            if (_panel == null)
                return;

            // Stays open if it was open. From the game's options screen (a modal) that needs one
            // more step: a new component is born on top of everything, so the rebuilt panel
            // would jump out over the options. It stays open BEHIND them instead.
            if (wasVisible)
            {
                _panel.Show();
                KeepModalOnTop();
            }
            else
            {
                _panel.Hide();
            }

            _panel.eventVisibilityChanged += OnPanelVisibilityChanged;

            // The old panel was unhooked before it went, so Unified UI heard nothing; tell it.
            UUIIntegration.SetPressed(wasVisible);

            if (!PerAsset.CreatorAsset.InEditor)
                CreateAssetPanel();
        }

        /// <summary>The building window, replacing the one that exists: where it stood, open if it was.</summary>
        private void CreateAssetPanel()
        {
            bool wasVisible = false;
            Vector3? position = null;

            if (_assetPanel != null)
            {
                wasVisible = _assetPanel.isVisible;
                position = _assetPanel.relativePosition;
                Destroy(_assetPanel.gameObject);
            }

            _assetPanel = UIView.GetAView().AddUIComponent(typeof(AssetPanel)) as AssetPanel;
            if (_assetPanel == null)
                return;

            _assetPanel.InitialPosition = position;
            if (wasVisible)
            {
                _assetPanel.Show();
                KeepModalOnTop();
            }
            else
            {
                _assetPanel.Hide();
            }

            CreatePropPanel();
        }

        /// <summary>The prop window, replacing the one that exists: where it stood, open if it was.</summary>
        private void CreatePropPanel()
        {
            bool wasVisible = false;
            Vector3? position = null;
            if (_propPanel != null)
            {
                wasVisible = _propPanel.isVisible;
                position = _propPanel.relativePosition;
                Destroy(_propPanel.gameObject);
            }

            _propPanel = UIView.GetAView().AddUIComponent(typeof(PropPanel)) as PropPanel;
            if (_propPanel == null)
                return;

            _propPanel.InitialPosition = position;
            if (wasVisible)
            {
                _propPanel.Show();
                KeepModalOnTop();
            }
            else
            {
                _propPanel.Hide();
            }
        }

        /// <summary>
        /// Puts the open modal (the options screen) and its dimming layer back above everything,
        /// our new panel included. Read from the IL of UIView.BringToFront (Volumetric Weather):
        /// a top-level component is re-numbered to the top, and when it is THE modal component
        /// the modal effect goes directly under it.
        /// </summary>
        private static void KeepModalOnTop()
        {
            try
            {
                UIComponent modal = UIView.GetModalComponent();
                if (modal == null)
                    return;

                UIComponent root = modal.GetRootContainer() ?? modal;
                UIComponent effect = UIView.GetAView().panelsLibraryModalEffect;

                if (effect != null && effect != root && effect.isVisible)
                    effect.BringToFront();

                root.BringToFront();

                Log.Msg("panel: rebuilt behind the open '" + root.name + "'" +
                        (effect != null && effect.isVisible ? " and its dimming" : ""));
            }
            catch (System.Exception e)
            {
                Log.Warn("panel: could not keep the options screen on top: " + e.Message);
            }
        }

        private void Update()
        {
            // A long frame into the log, with what ran in it (before anything here can return).
            FrameSpikes.Frame();

            // The asset editor: what is being made (a building, or something else), and its glass.
            PerAsset.CreatorAsset.Tick();

            // Don't steal a key while a text field has focus or a modal is up, otherwise typing
            // into a rename box toggles the panel.
            if (UIView.HasModalInput() || UIView.HasInputFocus())
            {
                _hotkeyWasDown = false;
                _pickerKeyWasDown = false;
                return;
            }

            // A part of the mod that stopped after an error says so, once (never from inside the
            // rendering where it failed, nor over another window).
            ErrorNotice.ShowPending();

            // The building picker's key (never Unified UI's). Not while a road tool is on: Network
            // Anarchy's editor grid is Alt+G there (IL of NetworkAnarchy.OnGUI, 2026-10-01), and a
            // player laying roads is not picking buildings. None in the asset editor.
            bool pickerDown = IsHotkeyDown(Settings.PickerKey);
            if (pickerDown && !_pickerKeyWasDown && !PerAsset.CreatorAsset.InEditor &&
                !(ToolsModifierControl.toolController != null && ToolsModifierControl.toolController.CurrentTool is NetTool))
            {
                PerAsset.AssetPicker.Toggle();
            }
            _pickerKeyWasDown = pickerDown;

            // When the button is registered, Unified UI owns the panel's hotkey (we hand it over as
            // UUIHotKeys.ActivationKey). Polling it here as well would toggle the panel twice per
            // press, which looks like the key doing nothing.
            if (UUIIntegration.IsRegistered)
                return;

            bool down = IsHotkeyDown(Settings.PanelKey);
            if (down && !_hotkeyWasDown)
                SetPanelVisible(_panel != null && !_panel.isVisible);

            _hotkeyWasDown = down;
        }

        private static bool IsHotkeyDown(SavedInputKey key)
        {
            if (key == null || key.Key == KeyCode.None)
                return false;

            bool control = Input.GetKey(KeyCode.LeftControl) || Input.GetKey(KeyCode.RightControl);
            bool shift = Input.GetKey(KeyCode.LeftShift) || Input.GetKey(KeyCode.RightShift);
            bool alt = Input.GetKey(KeyCode.LeftAlt) || Input.GetKey(KeyCode.RightAlt);

            return Input.GetKey(key.Key)
                && control == key.Control
                && shift == key.Shift
                && alt == key.Alt;
        }

        private void BuildButton()
        {
            UUIIntegration.Unregister();
            DestroyHudButton();

            int place = Settings.IconPlace != null ? Settings.IconPlace.value : Settings.Defaults.IconPlace;
            if (place == Settings.IconPlaces.Never)
            {
                // No button anywhere: the panel's key (polled in Update while Unified UI holds
                // nothing of ours) still opens it.
                Log.Msg("panel button: none (icon place = Never; the panel key opens the panel)");
                return;
            }

            bool wanted = place == Settings.IconPlaces.UnifiedUI;
            bool registered = wanted && UUIIntegration.Register(IconLoader.Load(), OnUUIToggled);

            // A fresh button starts inactive, but this also runs from the "Where to show mod icon"
            // row, and the panel may be open behind the options.
            if (registered && _panel != null)
                UUIIntegration.SetPressed(_panel.isVisible);

            // Falling back also covers "wanted Unified UI but it isn't installed", which would
            // otherwise leave the player with no button at all.
            if (!registered)
                CreateHudButton();

            Log.Msg("panel button: " + (registered ? "Unified UI" : "HUD button") + " (Unified UI wanted=" + wanted + ")");
        }

        /// <summary>The name of an icon place, for the log.</summary>
        public static string IconPlaceName(int place)
        {
            switch (place)
            {
                case Settings.IconPlaces.UnifiedUI: return "Unified UI";
                case Settings.IconPlaces.Toolbar: return "Toolbar";
                case Settings.IconPlaces.Never: return "Never";
                default: return "unknown " + place;
            }
        }

        private void CreateHudButton()
        {
            _hudButton = UIView.GetAView().AddUIComponent(typeof(ModButton)) as ModButton;
            if (_hudButton == null)
                return;

            _hudButton.OnClicked = () => SetPanelVisible(_panel == null || !_panel.isVisible);
        }

        /// <summary>
        /// Puts the HUD button where the settings say, after a Reset or a hand edit of
        /// RealGlass.xml. A drag writes those settings itself and does not come here.
        /// </summary>
        public static void PlaceHudButton()
        {
            if (Instance != null && Instance._hudButton != null)
                Instance._hudButton.Place();
        }

        private void DestroyHudButton()
        {
            if (_hudButton == null)
                return;

            Destroy(_hudButton.gameObject);
            _hudButton = null;
        }

        /// <summary>
        /// The panel is the single source of truth for "open". Unified UI keeps a flag of its own
        /// and toggles on that, so it is told about every change, whoever made it -- the close
        /// button, the key, the HUD button. See <see cref="UUIIntegration.SetPressed"/>.
        /// </summary>
        private void OnPanelVisibilityChanged(UIComponent component, bool visible)
        {
            UUIIntegration.SetPressed(visible);
        }

        private void OnUUIToggled(bool active)
        {
            Log.Msg("panel: Unified UI toggled it " + (active ? "on" : "off"));
            SetPanelVisible(active);
        }

        public void SetPanelVisible(bool visible)
        {
            if (_panel == null)
                return;

            if (visible)
            {
                _panel.Show();
                _panel.BringToFront();
            }
            else
            {
                _panel.Hide();
            }
        }

        private void OnLocaleChanged()
        {
            if (Settings.Language != null && Settings.Language.value != 0)
                return; // a language chosen on the options page does not follow the game's

            Log.Msg("localization: the game's language changed to '" + Localization.CurrentCode + "'; rebuilding the panel");
            CreatePanel();
        }

        private void OnDestroy()
        {
            FrameSpikes.End();
            LocaleManager.eventLocaleChanged -= OnLocaleChanged;
            UUIIntegration.Unregister();
            DestroyHudButton();
            PerAsset.AssetPicker.DestroyPicker();
            Water.ShorePaintTool.Remove();
            PerAsset.AssetSelection.Clear();
            PerAsset.PropSelection.Clear();
            PerAsset.PropOutline.Stop();

            if (_panel != null)
            {
                Destroy(_panel.gameObject);
                _panel = null;
            }

            if (_assetPanel != null)
            {
                Destroy(_assetPanel.gameObject);
                _assetPanel = null;
            }

            if (_propPanel != null)
            {
                Destroy(_propPanel.gameObject);
                _propPanel = null;
            }

            if (_brushPanel != null)
            {
                Destroy(_brushPanel.gameObject);
                _brushPanel = null;
            }

            if (Instance == this)
                Instance = null;
        }
    }
}
