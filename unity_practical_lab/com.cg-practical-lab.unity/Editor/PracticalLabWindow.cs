// CG PRACTICAL LAB (Unity) - メインウィンドウ（EditorWindow）。
//
// メニュー「Window > PRACTICAL LAB」から開く。
//
// ガイド再設計（デモプレイ第2回フィードバック対応、3ホスト共通の設計言語）:
// 用語: 「いまやること」「達成条件」「確認する」「次の手順へ」「次のModule」
// 構成:
// ヘッダー: 全体進捗%、現在の Lesson / Module 名
// 左カラム: Lesson 一覧（切替自由）+ Module 一覧（状態・ロック表示）
// 右カラム:
// 「いまやること」カード（最上部固定）: 現在の手順1件＋見分け方＋
// 自動チェック状態＋大きな「確認する」ボタン＋確認結果＋
// 「次の手順へ」「次のModuleへ」
// 達成条件チェックリスト（常時表示）: 条件ごとの状態マーカー
// （［合格］［未達成］［要確認］［未確認］）
// 目標・解説・全手順・注意事項は折りたたみ（Foldout）
// 練習環境: PL_Practice 配下の Lesson 専用エリアの作成・再構築
// （「このModuleを初期状態に戻す」はエリアを再構築し、手順を最初に戻す。
// 進捗（Clear・試行回数）は消さない）
// ヘッダーに教材バージョン（ProgressStore.LabVersion）を表示する。
// 進捗の移行・復旧が起きた場合はヘッダーにお知らせを表示する。
// 手順の進行:
// StepAutoDetector が選択変更等から手順完了を自動検知し、
// 手順に✓を付けて次の手順へ進める。検知できない手順は
// 「次の手順へ」で手動で進める。Module の最終判定は従来どおり
// バリデータ（「確認する」押下時）が行う。
// 開始の扱い:
// 進捗が無い初回はスタート画面（説明＋進め方3ステップ＋開始ボタン）を
// 出す。Module は選択しただけでは始まらず、「このModuleを始める」
// ボタンで開始する（開いたら急に始まっている状態にしない）。
//
// Module のロック規則: 前提 Module（データの prerequisites）が
// 全て Clear するまで選択できない。補足演習（supplementary）は
// いつでも選択でき、他の Module のロックには影響しない。

using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

namespace CG.PracticalLab.Editor
{
public sealed class PracticalLabWindow: EditorWindow
{
private const string PrefSelectedLesson = "CgPracticalLab.SelectedLesson";
private const string PrefSelectedModule = "CgPracticalLab.SelectedModule";

private LessonCatalog _catalog;
private List<LessonData> _allLessons;
private LessonData _currentLesson;
private string _selectedLessonId = "";
private string _selectedModuleId = "";

// 手順の進行状態（Module 選択のたびに初期化する）
private int _stepIndex;
private readonly HashSet<int> _completedSteps = new HashSet<int>();
private StepBaseline _stepBaseline;
private bool _baselineDetected;
private string _stepNotice = "";

private ModuleResult _lastResult;
private string _lastResultModuleId = "";

// 初回スタート画面をこのセッションで閉じたか
private bool _startDismissed;

// 折りたたみ状態（目標・解説・全手順・注意事項）
private bool _showObjective;
private bool _showExplanation;
private bool _showAllSteps = true;
private bool _showNotes;

private Vector2 _leftScroll;
private Vector2 _guideScroll;

[MenuItem("Window/PRACTICAL LAB")]
public static void Open()
{
var window = GetWindow<PracticalLabWindow>("PRACTICAL LAB");
window.minSize = new Vector2(680, 520);
window.Show();
}

private void OnEnable()
{
ReloadData();
Selection.selectionChanged += OnEditorStateChanged;
EditorApplication.hierarchyChanged += OnEditorStateChanged;
EditorApplication.projectChanged += OnEditorStateChanged;
string savedLesson = EditorPrefs.GetString(PrefSelectedLesson, "");
string savedModule = EditorPrefs.GetString(PrefSelectedModule, "");
if (!string.IsNullOrEmpty(savedLesson) && LessonLoader.LoadLesson(savedLesson)!= null)
{
SelectLesson(savedLesson, false);
if (!string.IsNullOrEmpty(savedModule)
&& _currentLesson!= null
&& _currentLesson.FindModule(savedModule)!= null)
{
SelectModule(savedModule, false);
}
}
if (_currentLesson == null && _catalog!= null && _catalog.Lessons.Count > 0)
{
SelectLesson(_catalog.Lessons[0].Id, false);
}
}

private void OnDisable()
{
Selection.selectionChanged -= OnEditorStateChanged;
EditorApplication.hierarchyChanged -= OnEditorStateChanged;
EditorApplication.projectChanged -= OnEditorStateChanged;
}

/// <summary>選択・階層・Project の変化で再描画し、自動検知を走らせる。</summary>
private void OnEditorStateChanged()
{
Repaint();
}

private void ReloadData()
{
_catalog = LessonLoader.LoadCatalog();
_allLessons = LessonLoader.LoadAllLessons();
}

// ---------------- 選択・開始状態 ----------------

private Dictionary<string, object> Progress
{
get { return ProgressStore.Load();}
}

private void SelectLesson(string lessonId, bool savePref)
{
_selectedLessonId = lessonId;
_currentLesson = LessonLoader.LoadLesson(lessonId);
_selectedModuleId = "";
_lastResult = null;
ResetStepState();
if (_currentLesson!= null && _currentLesson.Modules.Count > 0)
{
// 最初の未Clear（解放済み）Module を選ぶ。開始はしない。
ModuleData pick = _currentLesson.Modules[0];
for (int i = 0; i < _currentLesson.Modules.Count; i++)
{
ModuleData candidate = _currentLesson.Modules[i];
string status = ProgressStore.GetModuleStatus(
Progress, _currentLesson.LessonId, candidate.Id);
if (status!= ProgressStore.Cleared && IsUnlocked(candidate))
{
pick = candidate;
break;
}
}
SelectModule(pick.Id, false);
}
if (savePref)
{
EditorPrefs.SetString(PrefSelectedLesson, lessonId);
}
}

private void SelectModule(string moduleId, bool savePref)
{
_selectedModuleId = moduleId;
if (_lastResultModuleId!= moduleId)
{
_lastResult = null;
}
ResetStepState();
ModuleData module = CurrentModule;
if (module!= null && IsStarted(module))
{
// 開始済み Module は手順ガイドを復元する
// （Clear済みは全手順を完了として表示する）
string status = ProgressStore.GetModuleStatus(
Progress, _currentLesson.LessonId, module.Id);
if (status == ProgressStore.Cleared)
{
for (int i = 0; i < module.Steps.Count; i++)
{
_completedSteps.Add(i);
}
_stepIndex = module.Steps.Count > 0? module.Steps.Count - 1: 0;
}
ActivateStep(_stepIndex);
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

/// <summary>Module が開始済みか（「始める」ボタン押下後）。</summary>
private bool IsStarted(ModuleData module)
{
if (module == null || _currentLesson == null)
{
return false;
}
string status = ProgressStore.GetModuleStatus(
Progress, _currentLesson.LessonId, module.Id);
return status!= ProgressStore.NotStarted;
}

/// <summary>Module を開始する（進行中にし、手順ガイドを初期化する）。</summary>
private void StartModule(ModuleData module)
{
if (module == null || _currentLesson == null)
{
return;
}
string status = ProgressStore.GetModuleStatus(
Progress, _currentLesson.LessonId, module.Id);
if (status == ProgressStore.NotStarted)
{
ProgressStore.SetModuleStatus(
Progress, _currentLesson.LessonId, module.Id,
ProgressStore.InProgress, AllModuleIds(_currentLesson));
}
_lastResult = null;
ResetStepState();
ActivateStep(0);
_stepNotice = "Moduleを開始しました。まず「いまやること」の手順を行ってください。";
Repaint();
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
if (status!= ProgressStore.NotStarted)
{
return true;
}
for (int i = 0; i < module.Prerequisites.Count; i++)
{
string preStatus = ProgressStore.GetModuleStatus(
Progress, module.LessonId, module.Prerequisites[i]);
if (preStatus!= ProgressStore.Cleared)
{
return false;
}
}
return true;
}

// ---------------- 手順の進行と自動検知 ----------------

private void ResetStepState()
{
_stepIndex = 0;
_completedSteps.Clear();
_stepBaseline = null;
_baselineDetected = false;
_stepNotice = "";
}

/// <summary>
/// 手順を現在手順にし、その時点の状態を基準として記録する。
/// 基準時点で既に検知できている手順は自動では進めず、
/// 学習者の「次の手順へ」操作で進める（最初から満たされている
/// 手順で手応えなく進んでしまわないため）。
/// </summary>
private void ActivateStep(int index)
{
ModuleData module = CurrentModule;
if (module == null || module.Steps.Count == 0)
{
_stepIndex = 0;
_stepBaseline = null;
_baselineDetected = false;
return;
}
_stepIndex = Math.Max(0, Math.Min(index, module.Steps.Count - 1));
_stepBaseline = StepBaseline.Capture();
StepDetection detection = StepAutoDetector.Evaluate(
module.Steps[_stepIndex], _stepBaseline);
_baselineDetected = detection.Detected;
}

/// <summary>
/// 現在手順の自動検知を更新する。未達成→達成の遷移を検知したら
/// 手順に✓を付け、次の未完了手順へ進める。OnGUI から呼ぶ。
/// </summary>
private StepDetection UpdateStepDetection(ModuleData module)
{
if (module == null || module.Steps.Count == 0)
{
return new StepDetection();
}
if (_stepIndex < 0 || _stepIndex >= module.Steps.Count)
{
ActivateStep(_stepIndex);
}
StepDetection detection = StepAutoDetector.Evaluate(
module.Steps[_stepIndex], _stepBaseline);
if (detection.Detectable && detection.Detected
&&!_baselineDetected
&&!_completedSteps.Contains(_stepIndex))
{
int finished = _stepIndex;
_completedSteps.Add(finished);
int next = NextIncompleteStep(module, finished);
if (next >= 0)
{
_stepNotice = "手順 " + (finished + 1) + " ができました ✓ 次の手順へ進みます。";
ActivateStep(next);
// 遷移後の現在手順の検知結果を返し直す
detection = StepAutoDetector.Evaluate(
module.Steps[_stepIndex], _stepBaseline);
}
else
{
_stepNotice = "全ての手順が終わりました。「確認する」を押してください。";
}
}
return detection;
}

private int NextIncompleteStep(ModuleData module, int fromIndex)
{
for (int i = fromIndex + 1; i < module.Steps.Count; i++)
{
if (!_completedSteps.Contains(i))
{
return i;
}
}
for (int i = 0; i <= fromIndex && i < module.Steps.Count; i++)
{
if (!_completedSteps.Contains(i))
{
return i;
}
}
return -1;
}

private void AdvanceStepManually(ModuleData module)
{
if (module == null || module.Steps.Count == 0)
{
return;
}
_completedSteps.Add(_stepIndex);
int next = NextIncompleteStep(module, _stepIndex);
if (next >= 0)
{
_stepNotice = "";
ActivateStep(next);
}
else
{
_stepNotice = "全ての手順が終わりました。「確認する」を押してください。";
}
}

// ---------------- 描画 ----------------

private void OnGUI()
{
if (_catalog == null)
{
ReloadData();
}
if (ShowStartScreen())
{
DrawStartScreen();
return;
}
DrawHeader();
EditorGUILayout.BeginHorizontal();
DrawLeftColumn();
DrawGuideColumn();
EditorGUILayout.EndHorizontal();
}

private bool ShowStartScreen()
{
return!_startDismissed &&!ProgressStore.HasAnyProgress(Progress);
}

private void DrawStartScreen()
{
EditorGUILayout.BeginVertical(EditorStyles.helpBox);
EditorGUILayout.LabelField(
"CG PRACTICAL LAB — Unity編へようこそ（" + ProgressStore.LabVersion + "）",
EditorStyles.boldLabel);
EditorGUILayout.LabelField(
"この教材は、Unityを実際に操作しながらCGとゲーム制作の基礎を学ぶ"
+ "チュートリアルです。ガイドの指示どおりに操作し、結果をその場で"
+ "確認しながら進めます。進捗はこのPCの中だけに保存されます。",
EditorStyles.wordWrappedLabel);
EditorGUILayout.LabelField(
"進捗の保存先: ドキュメント内 CG_Practical_Lab/progress_unity.json"
+ "（プロジェクトの Library を消しても進捗は残ります）。",
EditorStyles.wordWrappedLabel);
DrawLoadNotice();
EditorGUILayout.Space();
EditorGUILayout.LabelField("進め方は3ステップです", EditorStyles.boldLabel);
EditorGUILayout.LabelField(
"1. 「いまやること」に表示された手順を、Unityで操作します。",
EditorStyles.wordWrappedLabel);
EditorGUILayout.LabelField(
"2. できたら「確認する」を押します。達成条件に［合格］が付いたら成功です。",
EditorStyles.wordWrappedLabel);
EditorGUILayout.LabelField(
"3. 「次の手順へ」や「次のModuleへ」で先へ進みます。"
+ "手順によっては、操作した時点で自動で✓が付きます。",
EditorStyles.wordWrappedLabel);
EditorGUILayout.Space();
EditorGUILayout.LabelField(
"練習はScene内の「PL_Practice」エリアの中だけで行います。"
+ "既存のGameObjectには触れません。",
EditorStyles.wordWrappedLabel);
EditorGUILayout.Space();

ModuleData firstModule = FirstModule();
string startLabel = firstModule!= null
? firstModule.Id + "「" + firstModule.Title + "」を始める"
: "学習を始める";
if (GUILayout.Button(startLabel, GUILayout.Height(36)))
{
if (_catalog!= null && _catalog.Lessons.Count > 0)
{
SelectLesson(_catalog.Lessons[0].Id, true);
ModuleData module = CurrentModule;
if (module!= null)
{
SelectModule(module.Id, true);
StartModule(module);
}
}
_startDismissed = true;
}
if (GUILayout.Button("Lesson一覧から選ぶ", GUILayout.Height(24)))
{
_startDismissed = true;
}
EditorGUILayout.EndVertical();
}

private ModuleData FirstModule()
{
if (_catalog == null || _catalog.Lessons.Count == 0)
{
return null;
}
LessonData lesson = LessonLoader.LoadLesson(_catalog.Lessons[0].Id);
if (lesson == null || lesson.Modules.Count == 0)
{
return null;
}
return lesson.Modules[0];
}

/// <summary>進捗の移行・復旧のお知らせ（起きた場合のみ表示）。</summary>
private void DrawLoadNotice()
{
string notice = ProgressStore.LastLoadNotice;
if (string.IsNullOrEmpty(notice))
{
return;
}
EditorGUILayout.BeginHorizontal();
EditorGUILayout.LabelField(
"お知らせ: " + notice, EditorStyles.wordWrappedLabel);
if (GUILayout.Button("閉じる", GUILayout.Width(60)))
{
ProgressStore.ClearLastLoadNotice();
}
EditorGUILayout.EndHorizontal();
}

private void DrawHeader()
{
EditorGUILayout.BeginVertical(EditorStyles.helpBox);
EditorGUILayout.LabelField(
"CG PRACTICAL LAB（" + ProgressStore.LabVersion + "）", EditorStyles.boldLabel);
DrawLoadNotice();
int total = 0;
int cleared = 0;
if (_allLessons!= null)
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
int percent = total > 0? (int)(100.0 * cleared / total): 0;
EditorGUILayout.LabelField(
"全体進捗: " + percent + "%（" + cleared + " / " + total + " Module）");
if (_currentLesson!= null)
{
ModuleData module = CurrentModule;
string line = "現在: " + _currentLesson.LessonId + " "
+ _currentLesson.Title;
if (module!= null)
{
line += " / " + module.Id + " " + module.Title;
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
"全ての学習進捗を初期化します。よろしいですか？\n"
+ "（直前の進捗はバックアップファイルに残ります）",
"リセットする", "キャンセル"))
{
ProgressStore.ResetAll();
_lastResult = null;
_startDismissed = false;
if (!string.IsNullOrEmpty(_selectedLessonId))
{
SelectLesson(_selectedLessonId, false);
}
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
if (_catalog!= null)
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
if (_currentLesson!= null)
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
ModuleData module = CurrentModule;
if (_currentLesson == null || module == null)
{
EditorGUILayout.LabelField("Lesson と Module を選択してください。");
EditorGUILayout.EndVertical();
return;
}

string status = ProgressStore.GetModuleStatus(
Progress, _currentLesson.LessonId, module.Id);
EditorGUILayout.LabelField(
module.Id + " " + module.Title + " [" + StatusText(status) + "]",
EditorStyles.boldLabel);
if (module.HasEstimatedMinutes)
{
EditorGUILayout.LabelField("目安時間: " + module.EstimatedMinutes + "分");
}

if (!IsStarted(module))
{
DrawStartModuleCard(module);
}
else
{
DrawNowCard(module);
}
DrawConditions(module);

_guideScroll = EditorGUILayout.BeginScrollView(_guideScroll);
DrawFoldouts(module);
DrawPracticeSection();
EditorGUILayout.EndScrollView();
EditorGUILayout.EndVertical();
}

// ---------------- いまやることカード ----------------

private void DrawStartModuleCard(ModuleData module)
{
EditorGUILayout.BeginVertical(EditorStyles.helpBox);
EditorGUILayout.LabelField("いまやること", EditorStyles.boldLabel);
EditorGUILayout.LabelField(
"このModuleはまだ始まっていません。始める前に内容を確認できます。",
EditorStyles.wordWrappedLabel);
if (!string.IsNullOrEmpty(module.Objective))
{
EditorGUILayout.LabelField(
"目標: " + module.Objective, EditorStyles.wordWrappedLabel);
}
EditorGUILayout.LabelField(
"進め方: 手順を操作する →「確認する」→「次の手順へ」／「次のModuleへ」",
EditorStyles.wordWrappedLabel);
if (!string.IsNullOrEmpty(_stepNotice))
{
EditorGUILayout.LabelField(_stepNotice, BoldWrapStyle);
}
if (GUILayout.Button("このModuleを始める", GUILayout.Height(36)))
{
StartModule(module);
}
DrawModuleResetButton(module);
EditorGUILayout.LabelField(
"練習エリアが散らかったときは「初期状態に戻す」で作り直せます"
+ "（進捗は消えません）。",
EditorStyles.miniLabel);
EditorGUILayout.EndVertical();
}

/// <summary>
/// 現在の Module の練習エリアを再構築するボタン。
/// 進捗（Clear・試行回数）は消さず、手順だけ最初に戻す。
/// </summary>
private void DrawModuleResetButton(ModuleData module)
{
if (!GUILayout.Button("このModuleを初期状態に戻す", GUILayout.Height(24)))
{
return;
}
if (EditorUtility.DisplayDialog(
"Moduleを初期状態に戻す",
module.Id + "「" + module.Title + "」の練習エリア（"
+ PracticeSceneUtility.RootName + " / " + _currentLesson.LessonId
+ "）を作り直し、手順を最初に戻します。\n"
+ "エリアの中の物は削除されますが、進捗（Clear・試行回数）は消えません。\n"
+ "（Ctrl+Zで取り消せます）",
"初期状態に戻す", "キャンセル"))
{
RebuildCurrentModuleArea(module);
}
}

private void RebuildCurrentModuleArea(ModuleData module)
{
GameObject area = PracticeSceneUtility.RebuildLessonArea(
_currentLesson.LessonId);
Selection.activeGameObject = area;
EditorGUIUtility.PingObject(area);
_lastResult = null;
ResetStepState();
if (IsStarted(module))
{
ActivateStep(0);
_stepNotice = "練習エリアを初期状態に戻しました。手順1から進めてください"
+ "（進捗はそのままです）。";
}
else
{
_stepNotice = "練習エリアを初期状態に戻しました。"
+ "「このModuleを始める」を押して手順1から進めてください"
+ "（進捗はそのままです）。";
}
Repaint();
}

private void DrawNowCard(ModuleData module)
{
StepDetection detection = UpdateStepDetection(module);
string status = ProgressStore.GetModuleStatus(
Progress, _currentLesson.LessonId, module.Id);
bool cleared = status == ProgressStore.Cleared;

EditorGUILayout.BeginVertical(EditorStyles.helpBox);
string cardTitle = module.Steps.Count > 0
? "いまやること（手順 " + (_stepIndex + 1) + " / " + module.Steps.Count + "）"
: "いまやること";
EditorGUILayout.LabelField(cardTitle, EditorStyles.boldLabel);

if (cleared)
{
EditorGUILayout.LabelField(
"Clearしました！おつかれさまでした。", BoldWrapStyle);
}

if (module.Steps.Count == 0)
{
EditorGUILayout.LabelField(
"（手順データがありません。タイトルに沿って実施してください）",
EditorStyles.wordWrappedLabel);
}
else
{
StepData step = module.Steps[_stepIndex];
EditorGUILayout.LabelField(step.Instruction, StepStyle);
if (!string.IsNullOrEmpty(step.Location))
{
EditorGUILayout.LabelField(
"操作場所: " + step.Location, EditorStyles.wordWrappedLabel);
}
string howToTell =!string.IsNullOrEmpty(detection.HowToTell)
? detection.HowToTell
: "操作が終わったら下の「確認する」を押してください。"
+ "達成条件に［合格］が付いたらできています。";
EditorGUILayout.LabelField(
"見分け方: " + howToTell, EditorStyles.wordWrappedLabel);
if (!string.IsNullOrEmpty(step.Hint))
{
EditorGUILayout.LabelField(
"ヒント: " + step.Hint, EditorStyles.wordWrappedLabel);
}
EditorGUILayout.LabelField(
AutoCheckText(detection), EditorStyles.wordWrappedLabel);
}

if (!string.IsNullOrEmpty(_stepNotice))
{
EditorGUILayout.LabelField(_stepNotice, BoldWrapStyle);
}

// 手順ナビゲーションと操作先表示
EditorGUILayout.BeginHorizontal();
using (new EditorGUI.DisabledScope(_stepIndex <= 0))
{
if (GUILayout.Button("前の手順へ", GUILayout.Width(90)))
{
_stepNotice = "";
ActivateStep(_stepIndex - 1);
}
}
bool isLastStep = module.Steps.Count == 0
|| _stepIndex >= module.Steps.Count - 1;
using (new EditorGUI.DisabledScope(isLastStep))
{
if (GUILayout.Button("次の手順へ", GUILayout.Width(90)))
{
AdvanceStepManually(module);
}
}
if (module.Steps.Count > 0)
{
UnityEngine.Object focusTarget = StepAutoDetector.ResolveFocusTarget(
module.Steps[_stepIndex].Focus);
if (focusTarget!= null)
{
if (GUILayout.Button("操作先を表示", GUILayout.Width(110)))
{
ShowFocusTarget(focusTarget);
}
}
}
EditorGUILayout.EndHorizontal();
if (isLastStep && module.Steps.Count > 0 &&!cleared)
{
EditorGUILayout.LabelField(
"最後の手順です。できたら「確認する」を押してください。",
EditorStyles.wordWrappedLabel);
}

// 判定ボタンと結果
if (GUILayout.Button("確認する", GUILayout.Height(36)))
{
DoCheck(module);
}
DrawResultInCard(module);

EditorGUILayout.BeginHorizontal();
bool canManual = _lastResult!= null
&& _lastResultModuleId == module.Id
&& _lastResult.Status == ModuleResultStatus.ManualPending
&& module.AllowManualCompletion
&&!cleared;
using (new EditorGUI.DisabledScope(!canManual))
{
if (GUILayout.Button("手動で完了にする", GUILayout.Height(24)))
{
ProgressStore.RecordAttempt(
Progress, _currentLesson.LessonId, module.Id,
true, true, AllModuleIds(_currentLesson));
_lastResult = null;
SelectModule(module.Id, false);
Repaint();
}
}
if (GUILayout.Button("やり直す", GUILayout.Height(24)))
{
ProgressStore.SetModuleStatus(
Progress, _currentLesson.LessonId, module.Id,
ProgressStore.InProgress, AllModuleIds(_currentLesson));
_lastResult = null;
ResetStepState();
ActivateStep(0);
_stepNotice = "最初からやり直します。手順1から進めてください。";
Repaint();
}
EditorGUILayout.EndHorizontal();
DrawModuleResetButton(module);
EditorGUILayout.LabelField(
"「やり直す」は進捗を進行中に戻します。"
+ "「初期状態に戻す」は練習エリアだけを作り直し、進捗は変えません。",
EditorStyles.miniLabel);

DrawNextButton(module, cleared);
EditorGUILayout.LabelField(
"進め方: いまやることを操作 →「確認する」→「次の手順へ」／「次のModuleへ」",
EditorStyles.miniLabel);
EditorGUILayout.EndVertical();
}

private string AutoCheckText(StepDetection detection)
{
if (!detection.Detectable)
{
return "自動チェック: この手順は自動で見分けられません。"
+ "できたら「次の手順へ」を押してください。";
}
if (detection.Detected && _completedSteps.Contains(_stepIndex))
{
return "自動チェック: できています ✓";
}
if (detection.Detected && _baselineDetected)
{
return "自動チェック: すでにできている状態です。"
+ "内容を確認したら「次の手順へ」で進めます。";
}
if (detection.Detected)
{
return "自動チェック: できています ✓";
}
return "自動チェック: まだです（操作すると自動で✓が付きます）";
}

private void DrawResultInCard(ModuleData module)
{
if (_lastResult == null || _lastResultModuleId!= module.Id)
{
return;
}
string summary;
switch (_lastResult.Status)
{
case ModuleResultStatus.Pass:
summary = "確認結果: Clear！「次のModuleへ」を押してください。";
break;
case ModuleResultStatus.Fail:
summary = "確認結果: 未達成の条件があります。達成条件の［未達成］を見て直し、"
+ "もう一度「確認する」を押してください。";
break;
case ModuleResultStatus.ManualPending:
summary = "確認結果: 自動判定は通過しました。達成条件の確認項目を"
+ "自分の目で確かめたら「手動で完了にする」を押してください。";
break;
default:
summary = "確認結果: 自動判定できない条件が含まれています。"
+ "確認項目を見て「手動で完了にする」を押してください。";
break;
}
EditorGUILayout.LabelField(summary, BoldWrapStyle);
for (int i = 0; i < _lastResult.Items.Count; i++)
{
ConditionResult item = _lastResult.Items[i];
EditorGUILayout.LabelField(
ResultMark(item.Status) + " " + item.Message,
EditorStyles.wordWrappedLabel);
}
}

private void DrawNextButton(ModuleData module, bool cleared)
{
ModuleData next = NextModule(module);
if (next!= null)
{
using (new EditorGUI.DisabledScope(!cleared))
{
if (GUILayout.Button("次のModuleへ", GUILayout.Height(30)))
{
SelectModule(next.Id, true);
StartModule(next);
}
}
if (!cleared)
{
EditorGUILayout.LabelField(
"「確認する」でClearすると「次のModuleへ」が押せるようになります。",
EditorStyles.miniLabel);
}
return;
}
// Lesson の最後の Module
if (!cleared)
{
return;
}
string nextLessonId = NextLessonId();
if (nextLessonId!= null)
{
if (GUILayout.Button("次のLessonへ", GUILayout.Height(30)))
{
SelectLesson(nextLessonId, true);
}
}
else
{
EditorGUILayout.LabelField(
"このLessonは完了です。全Lesson制覇おつかれさまでした！",
BoldWrapStyle);
}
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

private string NextLessonId()
{
if (_catalog == null)
{
return null;
}
for (int i = 0; i < _catalog.Lessons.Count - 1; i++)
{
if (_catalog.Lessons[i].Id == _selectedLessonId)
{
return _catalog.Lessons[i + 1].Id;
}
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
if (target is GameObject && SceneView.lastActiveSceneView!= null)
{
SceneView.lastActiveSceneView.FrameSelected();
}
}
catch (Exception)
{
// 表示補助で Editor を落とさない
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
if (cleared)
{
for (int i = 0; i < module.Steps.Count; i++)
{
_completedSteps.Add(i);
}
_stepNotice = "";
}
Repaint();
}

// ---------------- 達成条件チェックリスト ----------------

private void DrawConditions(ModuleData module)
{
EditorGUILayout.Space();
EditorGUILayout.LabelField("達成条件", EditorStyles.boldLabel);
if (module.ClearConditions.Count == 0)
{
EditorGUILayout.LabelField("（条件データがありません）");
return;
}
ModuleResult result = (_lastResult!= null && _lastResultModuleId == module.Id)
? _lastResult
: null;
string status = ProgressStore.GetModuleStatus(
Progress, _currentLesson.LessonId, module.Id);
for (int i = 0; i < module.ClearConditions.Count; i++)
{
ConditionData condition = module.ClearConditions[i];
string text = string.IsNullOrEmpty(condition.Description)
? condition.Type
: condition.Description;
EditorGUILayout.LabelField(
ConditionMark(result, condition, status)
+ " [" + condition.Type + "] " + text,
EditorStyles.wordWrappedLabel);
for (int j = 0; j < condition.Checklist.Count; j++)
{
EditorGUILayout.LabelField(
"　- " + condition.Checklist[j],
EditorStyles.wordWrappedLabel);
}
}
if (result == null && status!= ProgressStore.Cleared)
{
EditorGUILayout.LabelField(
"「確認する」を押すと、各条件に［合格］［未達成］［要確認］が付きます。",
EditorStyles.miniLabel);
}
}

/// <summary>
/// 条件ごとの状態マーカー。未確認（まだ確認していない）/
/// 合格 / 未達成 / 要確認（MANUAL・VISUAL など自動判定できない条件は
/// 本人の目で確認するまで要確認のまま）。手動完了でClearした場合は
/// 本人確認分も［合格］に読み替える。
/// </summary>
private static string ConditionMark(
ModuleResult result, ConditionData condition, string moduleStatus)
{
if (result == null)
{
return moduleStatus == ProgressStore.Cleared? "［合格］": "［未確認］";
}
for (int i = 0; i < result.Items.Count; i++)
{
ConditionResult item = result.Items[i];
if (item.Condition!= condition)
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
return moduleStatus == ProgressStore.Cleared
? "［合格］"
: "［要確認］";
}
}
return "［未確認］";
}

// ---------------- 折りたたみ（目標・解説・全手順・注意事項） ----------------

private void DrawFoldouts(ModuleData module)
{
EditorGUILayout.Space();
_showObjective = EditorGUILayout.Foldout(_showObjective, "目標");
if (_showObjective)
{
if (!string.IsNullOrEmpty(_currentLesson.Objective))
{
EditorGUILayout.LabelField(
"Lesson目標: " + _currentLesson.Objective,
EditorStyles.wordWrappedLabel);
}
if (!string.IsNullOrEmpty(module.Objective))
{
EditorGUILayout.LabelField(
module.Objective, EditorStyles.wordWrappedLabel);
}
}

_showExplanation = EditorGUILayout.Foldout(_showExplanation, "解説");
if (_showExplanation)
{
if (!string.IsNullOrEmpty(module.Explanation))
{
EditorGUILayout.LabelField(
module.Explanation, EditorStyles.wordWrappedLabel);
}
if (!string.IsNullOrEmpty(module.SourceJudgment))
{
EditorGUILayout.LabelField(
"文書上の判定方式: " + module.SourceJudgment,
EditorStyles.miniLabel);
}
}

_showAllSteps = EditorGUILayout.Foldout(_showAllSteps, "全手順");
if (_showAllSteps)
{
DrawAllSteps(module);
}

if (!string.IsNullOrEmpty(module.Notes))
{
_showNotes = EditorGUILayout.Foldout(_showNotes, "注意事項");
if (_showNotes)
{
EditorGUILayout.LabelField(
module.Notes, EditorStyles.wordWrappedLabel);
}
}
}

private void DrawAllSteps(ModuleData module)
{
if (module.Steps.Count == 0)
{
EditorGUILayout.LabelField(
"（手順データがありません）", EditorStyles.wordWrappedLabel);
return;
}
for (int i = 0; i < module.Steps.Count; i++)
{
StepData listed = module.Steps[i];
string mark;
if (_completedSteps.Contains(i))
{
mark = "✓";
}
else if (i == _stepIndex && IsStarted(module))
{
mark = "▶";
}
else
{
mark = "・";
}
string line = mark + " 手順 " + (i + 1) + ": " + listed.Instruction;
EditorGUILayout.LabelField(
line,
mark == "▶"? BoldWrapStyle: EditorStyles.wordWrappedLabel);
}
}

// ---------------- 練習環境 ----------------

private void DrawPracticeSection()
{
EditorGUILayout.Space();
EditorGUILayout.LabelField("練習環境", EditorStyles.boldLabel);
EditorGUILayout.LabelField(
"練習は「" + PracticeSceneUtility.RootName + " / "
+ _currentLesson.LessonId
+ "」の中だけで行います。既存の GameObject には触れません。"
+ "「このModuleを初期状態に戻す」（いまやることカード内）は、"
+ "エリアの再構築に加えて手順も最初に戻します。",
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
if (GUILayout.Button("練習エリアを初期状態に戻す", GUILayout.Width(180)))
{
if (EditorUtility.DisplayDialog(
"練習エリアを初期状態に戻す",
"「" + PracticeSceneUtility.RootName + " / "
+ _currentLesson.LessonId
+ "」を作り直します。エリアの中の物は削除されますが、"
+ "進捗（Clear・試行回数）は消えません。よろしいですか？\n"
+ "（Ctrl+Zで取り消せます）",
"初期状態に戻す", "キャンセル"))
{
GameObject area = PracticeSceneUtility.RebuildLessonArea(
_currentLesson.LessonId);
Selection.activeGameObject = area;
EditorGUIUtility.PingObject(area);
}
}
}
EditorGUILayout.EndHorizontal();
}

// ---------------- 表示補助 ----------------

private GUIStyle _boldWrapStyle;
private GUIStyle _stepStyle;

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

private GUIStyle StepStyle
{
get
{
if (_stepStyle == null)
{
_stepStyle = new GUIStyle(EditorStyles.wordWrappedLabel);
_stepStyle.fontStyle = FontStyle.Bold;
_stepStyle.fontSize = 13;
}
return _stepStyle;
}
}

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
