// CG PRACTICAL LAB (Unity) - メインウィンドウ（EditorWindow）。
//
// メニュー「Window > PRACTICAL LAB」から開く。
// 構成（Blender 編の N パネルと同じ流れ）:
//   ヘッダー: 全体進捗%、現在の Lesson / Module 名、Lesson 進捗
//   左カラム: Lesson 一覧（切替自由）+ Module 一覧（状態・ロック表示）
//   右カラム: Module ガイド（Blender 編ガイドと同順）
//     目標 → 解説 → 達成条件（条件ごとに状態マーカー）
//     → やること（全手順を番号付き一覧・現在手順を強調、
//        場所タグ・操作先表示ボタン・現在手順のヒント）
//     → 確認結果 → 注意事項 → ボタン群（確認する / 手動で完了にする /
//        やり直す / 次のModule）
//   練習環境: PL_Practice 配下の Lesson 専用エリアの作成・リセット
//
// Module のロック規則: 前提 Module（データの prerequisites）が
// 全て Clear するまで選択できない。補足演習（supplementary）は
// いつでも選択でき、他の Module のロックには影響しない。

using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace CG.PracticalLab.Editor
{
    public sealed class PracticalLabWindow : EditorWindow
    {
        private const string PrefSelectedLesson = "CgPracticalLab.SelectedLesson";
        private const string PrefSelectedModule = "CgPracticalLab.SelectedModule";

        private LessonCatalog _catalog;
        private List<LessonData> _allLessons;
        private LessonData _currentLesson;
        private string _selectedLessonId = "";
        private string _selectedModuleId = "";
        private int _stepIndex;
        private bool _hintRevealed;
        private ModuleResult _lastResult;
        private string _lastResultModuleId = "";

        private Vector2 _leftScroll;
        private Vector2 _guideScroll;

        [MenuItem("Window/PRACTICAL LAB")]
        public static void Open()
        {
            var window = GetWindow<PracticalLabWindow>("PRACTICAL LAB");
            window.minSize = new Vector2(640, 420);
            window.Show();
        }

        private void OnEnable()
        {
            ReloadData();
            string savedLesson = EditorPrefs.GetString(PrefSelectedLesson, "");
            string savedModule = EditorPrefs.GetString(PrefSelectedModule, "");
            if (!string.IsNullOrEmpty(savedLesson) && LessonLoader.LoadLesson(savedLesson) != null)
            {
                SelectLesson(savedLesson, false);
                if (!string.IsNullOrEmpty(savedModule)
                    && _currentLesson != null
                    && _currentLesson.FindModule(savedModule) != null)
                {
                    SelectModule(savedModule, false);
                }
            }
            if (_currentLesson == null && _catalog != null && _catalog.Lessons.Count > 0)
            {
                SelectLesson(_catalog.Lessons[0].Id, false);
            }
        }

        private void ReloadData()
        {
            _catalog = LessonLoader.LoadCatalog();
            _allLessons = LessonLoader.LoadAllLessons();
        }

        // ---------------- 選択状態 ----------------

        private Dictionary<string, object> Progress
        {
            get { return ProgressStore.Load(); }
        }

        private void SelectLesson(string lessonId, bool savePref)
        {
            _selectedLessonId = lessonId;
            _currentLesson = LessonLoader.LoadLesson(lessonId);
            _selectedModuleId = "";
            _stepIndex = 0;
            _hintRevealed = false;
            _lastResult = null;
            if (_currentLesson != null && _currentLesson.Modules.Count > 0)
            {
                SelectModule(_currentLesson.Modules[0].Id, false);
            }
            if (savePref)
            {
                EditorPrefs.SetString(PrefSelectedLesson, lessonId);
            }
        }

        private void SelectModule(string moduleId, bool savePref)
        {
            _selectedModuleId = moduleId;
            _stepIndex = 0;
            _hintRevealed = false;
            if (_lastResultModuleId != moduleId)
            {
                _lastResult = null;
            }
            if (_currentLesson != null)
            {
                // 開いた Module は「進行中」にする
                string status = ProgressStore.GetModuleStatus(
                    Progress, _currentLesson.LessonId, moduleId);
                if (status == ProgressStore.NotStarted)
                {
                    ProgressStore.SetModuleStatus(
                        Progress, _currentLesson.LessonId, moduleId,
                        ProgressStore.InProgress, AllModuleIds(_currentLesson));
                }
            }
            if (savePref)
            {
                EditorPrefs.SetString(PrefSelectedModule, moduleId);
            }
        }

        private ModuleData CurrentModule
        {
            get
            {
                if (_currentLesson == null)
                {
                    return null;
                }
                return _currentLesson.FindModule(_selectedModuleId);
            }
        }

        /// <summary>Lesson 完了判定の対象 Module ID（補足演習を除く）。</summary>
        private static List<string> AllModuleIds(LessonData lesson)
        {
            var ids = new List<string>();
            for (int i = 0; i < lesson.Modules.Count; i++)
            {
                if (!lesson.Modules[i].Supplementary)
                {
                    ids.Add(lesson.Modules[i].Id);
                }
            }
            return ids;
        }

        private bool IsUnlocked(ModuleData module)
        {
            if (module.Supplementary)
            {
                return true;
            }
            string status = ProgressStore.GetModuleStatus(
                Progress, module.LessonId, module.Id);
            if (status != ProgressStore.NotStarted)
            {
                return true;
            }
            for (int i = 0; i < module.Prerequisites.Count; i++)
            {
                string preStatus = ProgressStore.GetModuleStatus(
                    Progress, module.LessonId, module.Prerequisites[i]);
                if (preStatus != ProgressStore.Cleared)
                {
                    return false;
                }
            }
            return true;
        }

        // ---------------- 描画 ----------------

        private void OnGUI()
        {
            if (_catalog == null)
            {
                ReloadData();
            }
            DrawHeader();
            EditorGUILayout.BeginHorizontal();
            DrawLeftColumn();
            DrawGuideColumn();
            EditorGUILayout.EndHorizontal();
        }

        private void DrawHeader()
        {
            EditorGUILayout.BeginVertical(EditorStyles.helpBox);
            EditorGUILayout.LabelField("CG PRACTICAL LAB", EditorStyles.boldLabel);
            int total = 0;
            int cleared = 0;
            if (_allLessons != null)
            {
                for (int i = 0; i < _allLessons.Count; i++)
                {
                    LessonData lesson = _allLessons[i];
                    for (int j = 0; j < lesson.Modules.Count; j++)
                    {
                        ModuleData module = lesson.Modules[j];
                        if (module.Supplementary)
                        {
                            continue;
                        }
                        total++;
                        if (ProgressStore.GetModuleStatus(
                                Progress, lesson.LessonId, module.Id)
                            == ProgressStore.Cleared)
                        {
                            cleared++;
                        }
                    }
                }
            }
            int percent = total > 0 ? (int)(100.0 * cleared / total) : 0;
            EditorGUILayout.LabelField(
                "全体進捗: " + percent + "%（" + cleared + " / " + total + " Module）");
            if (_currentLesson != null)
            {
                ModuleData module = CurrentModule;
                string line = "現在: " + _currentLesson.LessonId + " "
                    + _currentLesson.Title;
                if (module != null)
                {
                    line += "  /  " + module.Id + " " + module.Title;
                }
                EditorGUILayout.LabelField(line);
            }
            EditorGUILayout.BeginHorizontal();
            if (GUILayout.Button("データを再読み込み", GUILayout.Width(130)))
            {
                LessonLoader.ClearCache();
                ReloadData();
                if (!string.IsNullOrEmpty(_selectedLessonId))
                {
                    SelectLesson(_selectedLessonId, false);
                }
            }
            if (GUILayout.Button("進捗をリセット", GUILayout.Width(110)))
            {
                if (EditorUtility.DisplayDialog(
                        "進捗のリセット",
                        "全ての学習進捗を初期化します。よろしいですか？",
                        "リセットする", "キャンセル"))
                {
                    ProgressStore.ResetAll();
                    _lastResult = null;
                    Repaint();
                }
            }
            EditorGUILayout.EndHorizontal();
            EditorGUILayout.EndVertical();
        }

        private void DrawLeftColumn()
        {
            EditorGUILayout.BeginVertical(GUILayout.Width(250));
            _leftScroll = EditorGUILayout.BeginScrollView(_leftScroll);
            EditorGUILayout.LabelField("Lesson", EditorStyles.boldLabel);
            if (_catalog != null)
            {
                for (int i = 0; i < _catalog.Lessons.Count; i++)
                {
                    CatalogLessonEntry entry = _catalog.Lessons[i];
                    string status = ProgressStore.GetLessonStatus(Progress, entry.Id);
                    string label = StatusMark(status) + " " + entry.Id + " " + entry.Title;
                    bool selected = entry.Id == _selectedLessonId;
                    if (selected)
                    {
                        GUI.backgroundColor = new Color(0.65f, 0.85f, 1.0f);
                    }
                    if (GUILayout.Button(label, GUILayout.MinHeight(24)))
                    {
                        SelectLesson(entry.Id, true);
                    }
                    GUI.backgroundColor = Color.white;
                }
            }
            EditorGUILayout.Space();
            EditorGUILayout.LabelField("Module", EditorStyles.boldLabel);
            if (_currentLesson != null)
            {
                for (int i = 0; i < _currentLesson.Modules.Count; i++)
                {
                    ModuleData module = _currentLesson.Modules[i];
                    string status = ProgressStore.GetModuleStatus(
                        Progress, _currentLesson.LessonId, module.Id);
                    bool unlocked = IsUnlocked(module);
                    string label = StatusMark(status) + " " + module.Id + " " + module.Title;
                    if (module.Supplementary)
                    {
                        label += "（補足）";
                    }
                    if (!unlocked)
                    {
                        label += "（ロック中）";
                    }
                    using (new EditorGUI.DisabledScope(!unlocked))
                    {
                        if (module.Id == _selectedModuleId)
                        {
                            GUI.backgroundColor = new Color(0.65f, 0.85f, 1.0f);
                        }
                        if (GUILayout.Button(label, GUILayout.MinHeight(22)))
                        {
                            SelectModule(module.Id, true);
                        }
                        GUI.backgroundColor = Color.white;
                    }
                }
            }
            EditorGUILayout.EndScrollView();
            EditorGUILayout.EndVertical();
        }

        private void DrawGuideColumn()
        {
            EditorGUILayout.BeginVertical();
            _guideScroll = EditorGUILayout.BeginScrollView(_guideScroll);
            ModuleData module = CurrentModule;
            if (_currentLesson == null || module == null)
            {
                EditorGUILayout.LabelField("Lesson と Module を選択してください。");
                EditorGUILayout.EndScrollView();
                EditorGUILayout.EndVertical();
                return;
            }

            string status = ProgressStore.GetModuleStatus(
                Progress, _currentLesson.LessonId, module.Id);
            EditorGUILayout.LabelField(
                module.Id + " " + module.Title + "  [" + StatusText(status) + "]",
                EditorStyles.boldLabel);
            if (module.HasEstimatedMinutes)
            {
                EditorGUILayout.LabelField("目安時間: " + module.EstimatedMinutes + "分");
            }
            if (!string.IsNullOrEmpty(_currentLesson.Objective))
            {
                EditorGUILayout.LabelField(
                    "Lesson目標: " + _currentLesson.Objective,
                    EditorStyles.wordWrappedLabel);
            }

            DrawSection("目標", module.Objective);
            DrawSection("解説", module.Explanation);
            DrawConditions(module);
            DrawSteps(module);
            DrawResult(module);
            DrawSection("注意事項", module.Notes);
            DrawActionButtons(module);
            if (!string.IsNullOrEmpty(module.SourceJudgment))
            {
                EditorGUILayout.LabelField(
                    "文書上の判定方式: " + module.SourceJudgment,
                    EditorStyles.miniLabel);
            }
            DrawPracticeSection();
            EditorGUILayout.EndScrollView();
            EditorGUILayout.EndVertical();
        }

        private static void DrawSection(string title, string body)
        {
            if (string.IsNullOrEmpty(body))
            {
                return;
            }
            EditorGUILayout.Space();
            EditorGUILayout.LabelField(title, EditorStyles.boldLabel);
            EditorGUILayout.LabelField(body, EditorStyles.wordWrappedLabel);
        }

        private GUIStyle _boldWrapStyle;

        private GUIStyle BoldWrapStyle
        {
            get
            {
                if (_boldWrapStyle == null)
                {
                    _boldWrapStyle = new GUIStyle(EditorStyles.wordWrappedLabel);
                    _boldWrapStyle.fontStyle = FontStyle.Bold;
                }
                return _boldWrapStyle;
            }
        }

        private void DrawSteps(ModuleData module)
        {
            EditorGUILayout.Space();
            EditorGUILayout.LabelField("やること（手順）", EditorStyles.boldLabel);
            if (module.Steps.Count == 0)
            {
                EditorGUILayout.LabelField(
                    "（手順データがありません。タイトルに沿って実施してください）",
                    EditorStyles.wordWrappedLabel);
                return;
            }
            if (_stepIndex < 0)
            {
                _stepIndex = 0;
            }
            if (_stepIndex >= module.Steps.Count)
            {
                _stepIndex = module.Steps.Count - 1;
            }
            // 全手順を番号付きで一覧表示する（現在の手順は ▶＋太字、
            // 終えた手順は ✓、まだの手順は ・）。
            for (int i = 0; i < module.Steps.Count; i++)
            {
                StepData listed = module.Steps[i];
                string mark = i < _stepIndex ? "✓" : (i == _stepIndex ? "▶" : "・");
                string line = mark + " 手順 " + (i + 1) + ": " + listed.Instruction;
                EditorGUILayout.LabelField(
                    line,
                    i == _stepIndex ? BoldWrapStyle : EditorStyles.wordWrappedLabel);
            }
            StepData step = module.Steps[_stepIndex];
            if (!string.IsNullOrEmpty(step.Location))
            {
                EditorGUILayout.LabelField(
                    "【場所：" + step.Location + "】", EditorStyles.wordWrappedLabel);
            }
            UnityEngine.Object focusTarget = ResolveFocusTarget(step.Focus);
            EditorGUILayout.BeginHorizontal();
            using (new EditorGUI.DisabledScope(_stepIndex <= 0))
            {
                if (GUILayout.Button("前の手順", GUILayout.Width(90)))
                {
                    _stepIndex--;
                    _hintRevealed = false;
                }
            }
            using (new EditorGUI.DisabledScope(_stepIndex >= module.Steps.Count - 1))
            {
                if (GUILayout.Button("次の手順", GUILayout.Width(90)))
                {
                    _stepIndex++;
                    _hintRevealed = false;
                }
            }
            if (focusTarget != null)
            {
                if (GUILayout.Button("操作先を表示", GUILayout.Width(110)))
                {
                    ShowFocusTarget(focusTarget);
                }
            }
            EditorGUILayout.EndHorizontal();
            if (!string.IsNullOrEmpty(step.Hint))
            {
                EditorGUILayout.LabelField(
                    "ヒント: " + step.Hint, EditorStyles.wordWrappedLabel);
            }
        }

        /// <summary>
        /// 手順の focus 定義から、選択・表示できる対象を解決する。
        /// 解決できない場合は null（ボタン自体を出さない）。例外は握りつぶす。
        /// </summary>
        private static UnityEngine.Object ResolveFocusTarget(FocusData focus)
        {
            if (focus == null)
            {
                return null;
            }
            try
            {
                string kind = (focus.Kind ?? "").ToLowerInvariant();
                if (kind == "object")
                {
                    if (string.IsNullOrEmpty(focus.Name))
                    {
                        return null;
                    }
                    Scene scene = SceneManager.GetActiveScene();
                    if (!scene.IsValid())
                    {
                        return null;
                    }
                    return SceneQuery.FindGameObject(scene, focus.Name, null);
                }
                if (kind == "inspector")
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
                        return component != null ? (UnityEngine.Object)component.gameObject : null;
                    }
                    return null;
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

        /// <summary>対象を選択し、Scene 内の対象なら Scene ビューで寄せる。</summary>
        private static void ShowFocusTarget(UnityEngine.Object target)
        {
            if (target == null)
            {
                return;
            }
            try
            {
                Selection.activeObject = target;
                EditorGUIUtility.PingObject(target);
                if (target is GameObject && SceneView.lastActiveSceneView != null)
                {
                    SceneView.lastActiveSceneView.FrameSelected();
                }
            }
            catch (Exception)
            {
                // 表示補助で Editor を落とさない
            }
        }

        private void DrawConditions(ModuleData module)
        {
            EditorGUILayout.Space();
            EditorGUILayout.LabelField("達成条件", EditorStyles.boldLabel);
            if (module.ClearConditions.Count == 0)
            {
                EditorGUILayout.LabelField("（条件データがありません）");
                return;
            }
            ModuleResult result = (_lastResult != null && _lastResultModuleId == module.Id)
                ? _lastResult
                : null;
            for (int i = 0; i < module.ClearConditions.Count; i++)
            {
                ConditionData condition = module.ClearConditions[i];
                string text = string.IsNullOrEmpty(condition.Description)
                    ? condition.Type
                    : condition.Description;
                EditorGUILayout.LabelField(
                    ConditionMark(result, condition) + " [" + condition.Type + "] " + text,
                    EditorStyles.wordWrappedLabel);
                for (int j = 0; j < condition.Checklist.Count; j++)
                {
                    EditorGUILayout.LabelField(
                        "　- " + condition.Checklist[j],
                        EditorStyles.wordWrappedLabel);
                }
            }
            if (result == null)
            {
                EditorGUILayout.LabelField(
                    "下の「確認する」を押すと、各条件に状態（合格／未達成／要確認）が付きます。",
                    EditorStyles.miniLabel);
            }
        }

        /// <summary>
        /// 条件ごとの状態マーカー。未確認（まだ確認していない）/
        /// 合格 / 未達成 / 要確認（MANUAL・VISUAL など自動判定できない条件は
        /// 本人の目で確認するまで要確認のまま）。
        /// </summary>
        private static string ConditionMark(ModuleResult result, ConditionData condition)
        {
            if (result == null)
            {
                return "［未確認］";
            }
            for (int i = 0; i < result.Items.Count; i++)
            {
                ConditionResult item = result.Items[i];
                if (item.Condition != condition)
                {
                    continue;
                }
                switch (item.Status)
                {
                    case ConditionStatus.Pass:
                        return "［合格］";
                    case ConditionStatus.Fail:
                        return "［未達成］";
                    default:
                        return "［要確認］";
                }
            }
            return "［未確認］";
        }

        private void DrawResult(ModuleData module)
        {
            if (_lastResult == null || _lastResultModuleId != module.Id)
            {
                return;
            }
            EditorGUILayout.Space();
            EditorGUILayout.LabelField("確認結果", EditorStyles.boldLabel);
            string summary;
            switch (_lastResult.Status)
            {
                case ModuleResultStatus.Pass:
                    summary = "Clear！ 条件を全て満たしています。";
                    break;
                case ModuleResultStatus.Fail:
                    summary = "未達成の条件があります。";
                    break;
                case ModuleResultStatus.ManualPending:
                    summary = "自動条件は満たしています。本人確認が残っています。";
                    break;
                default:
                    summary = "自動判定できない条件が含まれています。";
                    break;
            }
            EditorGUILayout.LabelField(summary, EditorStyles.wordWrappedLabel);
            for (int i = 0; i < _lastResult.Items.Count; i++)
            {
                ConditionResult item = _lastResult.Items[i];
                EditorGUILayout.LabelField(
                    ResultMark(item.Status) + " " + item.Message,
                    EditorStyles.wordWrappedLabel);
            }
        }

        private void DrawActionButtons(ModuleData module)
        {
            EditorGUILayout.Space();
            EditorGUILayout.BeginHorizontal();
            if (GUILayout.Button("確認する", GUILayout.Height(28)))
            {
                DoCheck(module);
            }
            bool canManual = _lastResult != null
                && _lastResultModuleId == module.Id
                && _lastResult.Status == ModuleResultStatus.ManualPending
                && module.AllowManualCompletion;
            using (new EditorGUI.DisabledScope(!canManual))
            {
                if (GUILayout.Button("手動で完了にする", GUILayout.Height(28)))
                {
                    ProgressStore.RecordAttempt(
                        Progress, _currentLesson.LessonId, module.Id,
                        true, true, AllModuleIds(_currentLesson));
                    _lastResult = null;
                    Repaint();
                }
            }
            if (GUILayout.Button("やり直す", GUILayout.Height(28)))
            {
                ProgressStore.SetModuleStatus(
                    Progress, _currentLesson.LessonId, module.Id,
                    ProgressStore.InProgress, AllModuleIds(_currentLesson));
                _stepIndex = 0;
                _hintRevealed = false;
                _lastResult = null;
                Repaint();
            }
            EditorGUILayout.EndHorizontal();

            ModuleData next = NextModule(module);
            string currentStatus = ProgressStore.GetModuleStatus(
                Progress, _currentLesson.LessonId, module.Id);
            using (new EditorGUI.DisabledScope(
                next == null || currentStatus != ProgressStore.Cleared))
            {
                if (GUILayout.Button("次のModuleへ", GUILayout.Height(24)))
                {
                    SelectModule(next.Id, true);
                }
            }
        }

        private void DoCheck(ModuleData module)
        {
            ModuleResult result = ValidatorEngine.EvaluateModule(module);
            _lastResult = result;
            _lastResultModuleId = module.Id;
            bool cleared = result.Status == ModuleResultStatus.Pass;
            ProgressStore.RecordAttempt(
                Progress, _currentLesson.LessonId, module.Id,
                cleared, false, AllModuleIds(_currentLesson));
            Repaint();
        }

        private ModuleData NextModule(ModuleData module)
        {
            if (_currentLesson == null)
            {
                return null;
            }
            int index = _currentLesson.Modules.IndexOf(module);
            if (index < 0 || index + 1 >= _currentLesson.Modules.Count)
            {
                return null;
            }
            return _currentLesson.Modules[index + 1];
        }

        private void DrawPracticeSection()
        {
            EditorGUILayout.Space();
            EditorGUILayout.LabelField("練習環境", EditorStyles.boldLabel);
            EditorGUILayout.LabelField(
                "練習は「" + PracticeSceneUtility.RootName + " / "
                + _currentLesson.LessonId
                + "」の中だけで行います。既存の GameObject には触れません。",
                EditorStyles.wordWrappedLabel);
            EditorGUILayout.BeginHorizontal();
            if (GUILayout.Button("練習エリアを作成", GUILayout.Width(130)))
            {
                GameObject area = PracticeSceneUtility.EnsureLessonArea(
                    _currentLesson.LessonId);
                Selection.activeGameObject = area;
                EditorGUIUtility.PingObject(area);
            }
            using (new EditorGUI.DisabledScope(
                PracticeSceneUtility.FindLessonArea(_currentLesson.LessonId) == null))
            {
                if (GUILayout.Button("練習エリアをリセット", GUILayout.Width(150)))
                {
                    if (EditorUtility.DisplayDialog(
                            "練習エリアのリセット",
                            "「" + PracticeSceneUtility.RootName + " / "
                            + _currentLesson.LessonId
                            + "」の中身だけを初期状態に戻します。よろしいですか？",
                            "リセットする", "キャンセル"))
                    {
                        PracticeSceneUtility.ResetLessonArea(_currentLesson.LessonId);
                    }
                }
            }
            EditorGUILayout.EndHorizontal();
        }

        // ---------------- 表示補助 ----------------

        private static string StatusMark(string status)
        {
            switch (status)
            {
                case ProgressStore.Cleared:
                    return "✓";
                case ProgressStore.InProgress:
                    return "▶";
                default:
                    return "・";
            }
        }

        private static string StatusText(string status)
        {
            switch (status)
            {
                case ProgressStore.Cleared:
                    return "Clear";
                case ProgressStore.InProgress:
                    return "進行中";
                default:
                    return "未着手";
            }
        }

        private static string ResultMark(ConditionStatus status)
        {
            switch (status)
            {
                case ConditionStatus.Pass:
                    return "[OK]";
                case ConditionStatus.Fail:
                    return "[未達成]";
                case ConditionStatus.ManualPending:
                    return "[本人確認]";
                default:
                    return "[判定不可]";
            }
        }
    }
}
