// CG PRACTICAL LAB (Unity) - 手順の自動検知（「やったら進む」の見える化）。
//
// ガイド再設計（デモプレイ第2回フィードバック対応）で追加。
// 手順データの expected_action と focus（操作先定義）を使い、
// 「いまやること」の手順が実施されたかどうかを Scene / Editor の
// 現在状態から推定する。あくまで手順ガイド用の補助であり、
// Module の最終判定は従来どおり ValidatorEngine（「確認する」）が行う。
//
// 検知の考え方:
// - focus がある手順: 対象 GameObject / Asset が選択されていること、
//   または対象名が手順開始後に Scene へ現れたことを検知する。
// - expected_action による推定: 再生（PLAY）/ 停止（STOP）/
//   Scene 保存（SAVE）/ GameObject 作成・削除 / 選択 /
//   ウィンドウを開く操作（Console 等のフォーカス）に対応する。
// - それ以外（理解・確認・数値入力など）は検知不能として返し、
//   学習者が「次の手順へ」で手動で進める。
//
// 「最初から条件が満たされている」手順でいきなり進んでしまわないよう、
// 手順が現在手順になった時点の状態を StepBaseline として記録し、
// PracticalLabWindow 側で「未達成 → 達成」の遷移だけを自動進行の
// 対象にする（本ファイルは現在状態の評価のみを担当する）。
//
// 判定処理で例外が発生しても Editor を落とさない（検知不能として返す）。

using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace CG.PracticalLab.Editor
{
    /// <summary>手順1件の自動検知結果。</summary>
    public sealed class StepDetection
    {
        /// <summary>この手順を自動で見分けられるか。</summary>
        public bool Detectable;

        /// <summary>現在状態で「できている」と見分けられるか。</summary>
        public bool Detected;

        /// <summary>学習者向けの「見分け方」（できている状態の説明）。</summary>
        public string HowToTell = "";
    }

    /// <summary>手順が現在手順になった時点の Scene / Editor 状態。</summary>
    public sealed class StepBaseline
    {
        public readonly HashSet<string> ObjectNames = new HashSet<string>();
        public int ObjectCount;
        public bool SceneSaved;

        /// <summary>手順の実施中に再生状態を観測したか（STOP 検知用）。</summary>
        public bool HasPlayed;

        public static StepBaseline Capture()
        {
            var baseline = new StepBaseline();
            try
            {
                Scene scene = SceneManager.GetActiveScene();
                if (scene.IsValid())
                {
                    List<GameObject> all = SceneQuery.AllGameObjects(scene);
                    baseline.ObjectCount = all.Count;
                    for (int i = 0; i < all.Count; i++)
                    {
                        baseline.ObjectNames.Add(all[i].name);
                    }
                    baseline.SceneSaved = !string.IsNullOrEmpty(scene.path)
                        && !scene.isDirty;
                }
                baseline.HasPlayed = EditorApplication.isPlaying;
            }
            catch (Exception)
            {
                // 記録できなくても検知は現在状態だけで続行できる
            }
            return baseline;
        }
    }

    public static class StepAutoDetector
    {
        // expected_action のキーワード → フォーカス中ウィンドウの型名断片
        private static readonly string[][] WindowRules =
        {
            new string[] { "CONSOLE", "ConsoleWindow", "Console" },
            new string[] { "PACKAGE_MANAGER", "PackageManagerWindow", "Package Manager" },
            new string[] { "ANIMATION_WINDOW", "AnimationWindow", "Animation" },
            new string[] { "INSPECTOR", "InspectorWindow", "Inspector" },
            new string[] { "PROJECT", "ProjectBrowser", "Project" },
            new string[] { "HIERARCHY", "SceneHierarchyWindow", "Hierarchy" },
            new string[] { "SCENE_VIEW", "SceneView", "Scene" },
            new string[] { "GAME_VIEW", "GameView", "Game" },
        };

        /// <summary>手順の現在状態を評価する。例外時は検知不能を返す。</summary>
        public static StepDetection Evaluate(StepData step, StepBaseline baseline)
        {
            var detection = new StepDetection();
            if (step == null)
            {
                return detection;
            }
            if (baseline == null)
            {
                baseline = StepBaseline.Capture();
            }
            try
            {
                baseline.HasPlayed = baseline.HasPlayed || EditorApplication.isPlaying;

                // 1. focus（操作先）による検知を優先する
                if (step.Focus != null && EvaluateFocus(step.Focus, baseline, detection))
                {
                    return detection;
                }

                // 2. expected_action のキーワードによる推定
                string action = (step.ExpectedAction ?? "").ToUpperInvariant();
                if (action.Length == 0)
                {
                    return detection;
                }
                if (EvaluateAction(action, baseline, detection))
                {
                    return detection;
                }
            }
            catch (Exception)
            {
                return new StepDetection();
            }
            return detection;
        }

        // ---------------- focus による検知 ----------------

        private static bool EvaluateFocus(
            FocusData focus, StepBaseline baseline, StepDetection detection)
        {
            string kind = (focus.Kind ?? "").ToLowerInvariant();
            if (kind == "object" || kind == "inspector")
            {
                GameObject target = ResolveFocusGameObject(focus);
                string label = FocusLabel(focus);
                detection.Detectable = true;
                detection.HowToTell = "Hierarchyで「" + label + "」が選択されていること";
                if (target == null)
                {
                    detection.Detected = false;
                    return true;
                }
                bool selected = IsSelected(target);
                // 手順開始後に現れた対象は、作成・リネームの結果として検知する
                bool appeared = !baseline.ObjectNames.Contains(target.name);
                detection.Detected = selected || appeared;
                return true;
            }
            if (kind == "asset")
            {
                UnityEngine.Object asset = ResolveFocusTarget(focus);
                string label = !string.IsNullOrEmpty(focus.Name)
                    ? focus.Name
                    : focus.Path;
                detection.Detectable = true;
                detection.HowToTell = "Projectで「" + label + "」が選択されていること";
                detection.Detected = asset != null
                    && Selection.activeObject == asset;
                return true;
            }
            return false;
        }

        private static string FocusLabel(FocusData focus)
        {
            if (!string.IsNullOrEmpty(focus.Name))
            {
                return CleanPattern(focus.Name);
            }
            if (!string.IsNullOrEmpty(focus.Component))
            {
                return focus.Component + " を持つ GameObject";
            }
            return "対象";
        }

        /// <summary>名前パターン（正規表現）を学習者向け表示に整える。</summary>
        public static string CleanPattern(string pattern)
        {
            if (string.IsNullOrEmpty(pattern))
            {
                return "";
            }
            string text = pattern.Trim();
            if (text.StartsWith("^"))
            {
                text = text.Substring(1);
            }
            if (text.EndsWith("$"))
            {
                text = text.Substring(0, text.Length - 1);
            }
            text = text.Replace(".*", "…").Replace("\\", "");
            return text;
        }

        private static bool IsSelected(GameObject target)
        {
            if (target == null)
            {
                return false;
            }
            if (Selection.activeGameObject == target)
            {
                return true;
            }
            GameObject[] selected = Selection.gameObjects;
            if (selected != null)
            {
                for (int i = 0; i < selected.Length; i++)
                {
                    if (selected[i] == target)
                    {
                        return true;
                    }
                }
            }
            return false;
        }

        // ---------------- expected_action による推定 ----------------

        private static bool EvaluateAction(
            string action, StepBaseline baseline, StepDetection detection)
        {
            Scene scene = SceneManager.GetActiveScene();

            if (action.Contains("STOP"))
            {
                detection.Detectable = true;
                detection.HowToTell = "再生が停止していること（再生ボタンが押されていない状態）";
                detection.Detected = baseline.HasPlayed && !EditorApplication.isPlaying;
                return true;
            }
            if (action.Contains("PLAY"))
            {
                detection.Detectable = true;
                detection.HowToTell = "Gameビューが再生中であること（再生ボタンが押された状態）";
                detection.Detected = EditorApplication.isPlaying;
                return true;
            }
            if (action.Contains("SAVE"))
            {
                detection.Detectable = true;
                detection.HowToTell = "Sceneが保存されていること（Scene名に変更マークが付いていない状態）";
                detection.Detected = scene.IsValid()
                    && !string.IsNullOrEmpty(scene.path)
                    && !scene.isDirty;
                return true;
            }
            if (action.Contains("DELETE") || action.Contains("REMOVE"))
            {
                detection.Detectable = true;
                detection.HowToTell = "対象がHierarchyから消えていること";
                detection.Detected = scene.IsValid()
                    && SceneQuery.AllGameObjects(scene).Count < baseline.ObjectCount;
                return true;
            }
            if (action.Contains("CREATE") || action.Contains("ADD")
                || action.Contains("DUPLICATE"))
            {
                if (action.Contains("GAMEOBJECT") || action.Contains("OBJECT")
                    || action.Contains("CUBE") || action.Contains("SPHERE")
                    || action.Contains("PLANE") || action.Contains("CYLINDER")
                    || action.Contains("CAPSULE") || action.Contains("EMPTY")
                    || action.Contains("DUPLICATE"))
                {
                    detection.Detectable = true;
                    detection.HowToTell = "Hierarchyに新しいGameObjectが増えていること";
                    detection.Detected = scene.IsValid()
                        && SceneQuery.AllGameObjects(scene).Count > baseline.ObjectCount;
                    return true;
                }
                // Script / Asset 作成などは focus 側で拾えない限り検知しない
                return false;
            }
            if (action.Contains("SELECT"))
            {
                detection.Detectable = true;
                detection.HowToTell = "Hierarchyで対象が選択されていること";
                detection.Detected = Selection.activeGameObject != null;
                return true;
            }
            for (int i = 0; i < WindowRules.Length; i++)
            {
                if (action.Contains(WindowRules[i][0]))
                {
                    detection.Detectable = true;
                    detection.HowToTell = WindowRules[i][2]
                        + "ウィンドウが開いて操作できる状態であること";
                    EditorWindow focused = EditorWindow.focusedWindow;
                    detection.Detected = focused != null
                        && focused.GetType().FullName.Contains(WindowRules[i][1]);
                    return true;
                }
            }
            return false;
        }

        // ---------------- focus 対象の解決（ガイド表示と共用） ----------------

        /// <summary>
        /// 手順の focus 定義から、選択・表示できる対象を解決する。
        /// 解決できない場合は null。例外は握りつぶす。
        /// </summary>
        public static UnityEngine.Object ResolveFocusTarget(FocusData focus)
        {
            if (focus == null)
            {
                return null;
            }
            try
            {
                string kind = (focus.Kind ?? "").ToLowerInvariant();
                if (kind == "object" || kind == "inspector")
                {
                    return ResolveFocusGameObject(focus);
                }
                if (kind == "asset")
                {
                    if (!string.IsNullOrEmpty(focus.Path))
                    {
                        return AssetDatabase.LoadMainAssetAtPath(focus.Path);
                    }
                    if (!string.IsNullOrEmpty(focus.Name))
                    {
                        string[] guids = AssetDatabase.FindAssets(focus.Name);
                        if (guids != null && guids.Length > 0)
                        {
                            string path = AssetDatabase.GUIDToAssetPath(guids[0]);
                            if (!string.IsNullOrEmpty(path))
                            {
                                return AssetDatabase.LoadMainAssetAtPath(path);
                            }
                        }
                    }
                    return null;
                }
            }
            catch (Exception)
            {
                return null;
            }
            return null;
        }

        private static GameObject ResolveFocusGameObject(FocusData focus)
        {
            Scene scene = SceneManager.GetActiveScene();
            if (!scene.IsValid())
            {
                return null;
            }
            if (!string.IsNullOrEmpty(focus.Name))
            {
                return SceneQuery.FindGameObject(scene, focus.Name, null);
            }
            if (!string.IsNullOrEmpty(focus.Component))
            {
                Type type = ValidatorEngine.ResolveComponentType(focus.Component);
                if (type == null)
                {
                    return null;
                }
                Component component = SceneQuery.FindComponent(scene, type, null);
                return component != null ? component.gameObject : null;
            }
            return null;
        }
    }
}
