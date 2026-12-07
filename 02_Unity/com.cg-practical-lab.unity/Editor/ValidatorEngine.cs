// CG PRACTICAL LAB (Unity) - Clear条件（clear_conditions）の判定エンジン。
//
// 設計方針（Blender 編 validators/engine.py と同一）:
// - 判定は「結果の状態」に対して行う。操作履歴は記録しない。
// - 可能な限り Scene の実データを直接検査し、UI 依存の判定は補助にする。
// - 数値の等値比較には浮動小数点の許容誤差を設ける。
// - 判定処理で例外が発生しても Editor を落とさない。
//
// 対応する条件タイプ:
// - STATE    : Scene や Editor の状態（GameObject数、再生中かどうか等）
// - PROPERTY : GameObject / Component のプロパティ値の比較
//              （SerializedObject のドットパスで辿る）
// - STRUCTURE: 構造の検査（GameObject の存在、Component の有無、親子関係）
// - MANUAL   : 本人確認。エンジンは「手動確認待ち」を返す
// - VISUAL   : 視覚確認。Editor 内では合否を確定せず、checklist を提示して
//              本人確認（MANUAL_PENDING、degraded_from="VISUAL"）へ縮退させる
// - CUSTOM 等: 未実装として NOT_IMPLEMENTED を返す
//
// 条件の書式（Module JSON の clear_conditions）:
//   {"type": "STATE", "target": "scene", "property": "gameobject_count",
//    "operator": ">=", "value": 1, "description": "学習者向けの説明文"}
//   {"type": "PROPERTY", "target": "gameobject", "name_pattern": "^Main Camera$",
//    "component": "Camera", "property": "orthographic",
//    "operator": "==", "value": true, "description": "..."}
//   {"type": "STRUCTURE", "check": "component_exists",
//    "component": "ReflectionProbe", "operator": ">=", "value": 1,
//    "description": "..."}
//   {"type": "MANUAL", "description": "...", "checklist": ["確認項目", ...]}
//   {"type": "VISUAL", "description": "...", "checklist": ["確認項目", ...]}
//
// STATE の target / property:
//   scene  -> gameobject_count / root_count / name
//   editor -> is_playing / is_paused
//   app    -> version（Unity バージョン文字列。== / != のみ意味を持つ）
//   project-> scene_path / scene_dirty
//
// PROPERTY の target:
//   gameobject -> name_pattern（正規表現）/ tag で対象を特定し、
//                 component があればその Component、なければ GameObject 自体の
//                 SerializedProperty を property（ドットパス）で辿る
//   component  -> component で指定した型の最初の Component を対象にする
//   対応する SerializedProperty 型: Integer / Float / Boolean / String /
//   Enum（文字列なら列挙名、数値ならインデックスと比較）/ ObjectReference
//   （null 判定と参照先の名前比較のみ）。それ以外は NOT_IMPLEMENTED。

using System;
using System.Collections.Generic;
using System.Reflection;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace CG.PracticalLab.Editor
{
    public enum ConditionStatus
    {
        Pass,
        Fail,
        ManualPending,
        NotImplemented,
    }

    public enum ModuleResultStatus
    {
        Pass,
        Fail,
        ManualPending,
        NotImplemented,
    }

    public sealed class ConditionResult
    {
        public ConditionData Condition;
        public ConditionStatus Status;
        public string Message = "";
        public string CurrentValue = "";
        /// <summary>VISUAL から縮退した場合に "VISUAL" が入る。</summary>
        public string DegradedFrom = "";
    }

    public sealed class ModuleResult
    {
        public ModuleResultStatus Status;
        public readonly List<ConditionResult> Items = new List<ConditionResult>();
    }

    public static class ValidatorEngine
    {
        private const double FloatTolerance = 1e-4;

        // ---------------- Module 全体の判定 ----------------

        public static ModuleResult EvaluateModule(ModuleData module)
        {
            var result = new ModuleResult();
            bool hasFail = false;
            bool hasManual = false;
            bool hasNotImplemented = false;
            for (int i = 0; i < module.ClearConditions.Count; i++)
            {
                ConditionResult item = EvaluateCondition(module.ClearConditions[i]);
                result.Items.Add(item);
                if (item.Status == ConditionStatus.Fail)
                {
                    hasFail = true;
                }
                else if (item.Status == ConditionStatus.ManualPending)
                {
                    hasManual = true;
                }
                else if (item.Status == ConditionStatus.NotImplemented)
                {
                    hasNotImplemented = true;
                }
            }
            // 総合判定の優先順位: FAIL > MANUAL_PENDING > NOT_IMPLEMENTED > PASS
            if (hasFail)
            {
                result.Status = ModuleResultStatus.Fail;
            }
            else if (hasManual)
            {
                result.Status = ModuleResultStatus.ManualPending;
            }
            else if (hasNotImplemented)
            {
                result.Status = ModuleResultStatus.NotImplemented;
            }
            else
            {
                result.Status = ModuleResultStatus.Pass;
            }
            return result;
        }

        // ---------------- 条件1件の判定 ----------------

        public static ConditionResult EvaluateCondition(ConditionData condition)
        {
            var result = new ConditionResult();
            result.Condition = condition;
            string type = (condition.Type ?? "").ToUpperInvariant();
            try
            {
                switch (type)
                {
                    case "MANUAL":
                        result.Status = ConditionStatus.ManualPending;
                        result.Message = BuildManualMessage(condition, false);
                        break;
                    case "VISUAL":
                        result.Status = ConditionStatus.ManualPending;
                        result.DegradedFrom = "VISUAL";
                        result.Message = BuildManualMessage(condition, true);
                        break;
                    case "STATE":
                        EvaluateState(condition, result);
                        break;
                    case "PROPERTY":
                        EvaluateProperty(condition, result);
                        break;
                    case "STRUCTURE":
                        EvaluateStructure(condition, result);
                        break;
                    default:
                        result.Status = ConditionStatus.NotImplemented;
                        result.Message = "未知の判定タイプです: " + type;
                        break;
                }
            }
            catch (Exception ex)
            {
                // 判定で Editor を落とさない
                result.Status = ConditionStatus.Fail;
                result.Message = "判定中に問題が発生しました（" + ex.Message + "）。";
            }
            return result;
        }

        private static string BuildManualMessage(ConditionData condition, bool visual)
        {
            string message = visual
                ? "視覚確認（本人確認）: "
                    + (string.IsNullOrEmpty(condition.Description)
                        ? "画面の結果を目で確認してください。"
                        : condition.Description)
                : (string.IsNullOrEmpty(condition.Description)
                    ? "本人確認が必要です。"
                    : condition.Description);
            if (condition.Checklist.Count > 0)
            {
                message += "\n確認項目:";
                for (int i = 0; i < condition.Checklist.Count; i++)
                {
                    message += "\n・" + condition.Checklist[i];
                }
            }
            return message;
        }

        // ---------------- STATE ----------------

        private static void EvaluateState(ConditionData condition, ConditionResult result)
        {
            object actual;
            if (!TryResolveState(condition.Target, condition.Property, out actual))
            {
                result.Status = ConditionStatus.Fail;
                result.Message = "現在の状態を取得できませんでした（"
                    + condition.Target + "." + condition.Property
                    + "）。Scene や Editor の状態を確認してください。";
                return;
            }
            result.CurrentValue = FormatValue(actual);
            if (Compare(actual, condition.Operator, condition.Value))
            {
                result.Status = ConditionStatus.Pass;
                result.Message = string.IsNullOrEmpty(condition.Description)
                    ? "条件を満たしています。"
                    : condition.Description;
            }
            else
            {
                result.Status = ConditionStatus.Fail;
                result.Message = "未達成: "
                    + (string.IsNullOrEmpty(condition.Description)
                        ? condition.Target + "." + condition.Property
                        : condition.Description)
                    + "（現在: " + FormatValue(actual)
                    + " / 必要: " + condition.Operator + " " + FormatValue(condition.Value) + "）";
            }
        }

        private static bool TryResolveState(string target, string property, out object actual)
        {
            actual = null;
            Scene scene = SceneManager.GetActiveScene();
            switch ((target ?? "").ToLowerInvariant())
            {
                case "scene":
                    switch (property)
                    {
                        case "gameobject_count":
                        case "object_count":
                            actual = SceneQuery.AllGameObjects(scene).Count;
                            return true;
                        case "root_count":
                            actual = scene.rootCount;
                            return true;
                        case "name":
                            actual = scene.name;
                            return true;
                        default:
                            return false;
                    }
                case "editor":
                    switch (property)
                    {
                        case "is_playing":
                            actual = EditorApplication.isPlaying;
                            return true;
                        case "is_paused":
                            actual = EditorApplication.isPaused;
                            return true;
                        default:
                            return false;
                    }
                case "app":
                case "application":
                    if (property == "version")
                    {
                        actual = Application.unityVersion;
                        return true;
                    }
                    return false;
                case "project":
                    switch (property)
                    {
                        case "scene_path":
                            actual = scene.path;
                            return true;
                        case "scene_dirty":
                            actual = scene.isDirty;
                            return true;
                        default:
                            return false;
                    }
                default:
                    return false;
            }
        }

        // ---------------- PROPERTY ----------------

        private static void EvaluateProperty(ConditionData condition, ConditionResult result)
        {
            UnityEngine.Object targetObject = null;
            string targetLabel = "";
            string target = (condition.Target ?? "").ToLowerInvariant();
            Scene scene = SceneManager.GetActiveScene();

            if (target == "gameobject")
            {
                GameObject go = SceneQuery.FindGameObject(
                    scene, condition.NamePattern, condition.Tag);
                if (go == null)
                {
                    result.Status = ConditionStatus.Fail;
                    result.Message = "対象の GameObject が見つかりません（"
                        + DescribeSelector(condition) + "）。";
                    return;
                }
                targetLabel = go.name;
                if (!string.IsNullOrEmpty(condition.Component))
                {
                    Type componentType = ResolveComponentType(condition.Component);
                    Component component = componentType != null
                        ? go.GetComponent(componentType)
                        : null;
                    if (component == null)
                    {
                        result.Status = ConditionStatus.Fail;
                        result.Message = "GameObject「" + go.name + "」に Component「"
                            + condition.Component + "」が付いていません。";
                        return;
                    }
                    targetObject = component;
                    targetLabel = go.name + " / " + condition.Component;
                }
                else
                {
                    targetObject = go;
                }
            }
            else if (target == "component")
            {
                Type componentType = ResolveComponentType(condition.Component);
                Component component = componentType != null
                    ? SceneQuery.FindComponent(scene, componentType, condition.NamePattern)
                    : null;
                if (component == null)
                {
                    result.Status = ConditionStatus.Fail;
                    result.Message = "Component「" + condition.Component
                        + "」が Scene 内に見つかりません。";
                    return;
                }
                targetObject = component;
                targetLabel = component.gameObject.name + " / " + condition.Component;
            }
            else
            {
                result.Status = ConditionStatus.NotImplemented;
                result.Message = "PROPERTY の target が未対応です: " + condition.Target;
                return;
            }

            var serialized = new SerializedObject(targetObject);
            SerializedProperty property = serialized.FindProperty(condition.Property);
            if (property == null)
            {
                result.Status = ConditionStatus.Fail;
                result.Message = "プロパティが見つかりません（"
                    + targetLabel + "." + condition.Property + "）。";
                return;
            }

            object actual;
            if (!TryReadProperty(property, condition.Value, out actual))
            {
                result.Status = ConditionStatus.NotImplemented;
                result.Message = "このプロパティ型は自動判定に未対応です（"
                    + targetLabel + "." + condition.Property + "）。";
                return;
            }
            result.CurrentValue = FormatValue(actual);
            if (Compare(actual, condition.Operator, condition.Value))
            {
                result.Status = ConditionStatus.Pass;
                result.Message = string.IsNullOrEmpty(condition.Description)
                    ? "条件を満たしています。"
                    : condition.Description;
            }
            else
            {
                result.Status = ConditionStatus.Fail;
                result.Message = "未達成: "
                    + (string.IsNullOrEmpty(condition.Description)
                        ? targetLabel + "." + condition.Property
                        : condition.Description)
                    + "（現在: " + FormatValue(actual)
                    + " / 必要: " + condition.Operator + " " + FormatValue(condition.Value) + "）";
            }
        }

        private static bool TryReadProperty(
            SerializedProperty property, object expected, out object actual)
        {
            actual = null;
            switch (property.propertyType)
            {
                case SerializedPropertyType.Integer:
                    actual = (double)property.intValue;
                    return true;
                case SerializedPropertyType.Float:
                    actual = (double)property.floatValue;
                    return true;
                case SerializedPropertyType.Boolean:
                    actual = property.boolValue;
                    return true;
                case SerializedPropertyType.String:
                    actual = property.stringValue;
                    return true;
                case SerializedPropertyType.Enum:
                    // 期待値が文字列なら列挙名、数値ならインデックスで表す
                    if (expected is string)
                    {
                        string[] names = property.enumNames;
                        int index = property.enumValueIndex;
                        actual = (names != null && index >= 0 && index < names.Length)
                            ? names[index]
                            : "";
                    }
                    else
                    {
                        actual = (double)property.enumValueIndex;
                    }
                    return true;
                case SerializedPropertyType.ObjectReference:
                    actual = property.objectReferenceValue;
                    return true;
                default:
                    return false;
            }
        }

        // ---------------- STRUCTURE ----------------

        private static void EvaluateStructure(ConditionData condition, ConditionResult result)
        {
            Scene scene = SceneManager.GetActiveScene();
            string check = (condition.Check ?? "").ToLowerInvariant();
            int count;
            string subject;
            switch (check)
            {
                case "gameobject_exists":
                {
                    var matches = SceneQuery.FindGameObjects(
                        scene, condition.NamePattern, condition.Tag);
                    count = matches.Count;
                    subject = "GameObject（" + DescribeSelector(condition) + "）";
                    break;
                }
                case "component_exists":
                {
                    Type componentType = ResolveComponentType(condition.Component);
                    if (componentType == null)
                    {
                        result.Status = ConditionStatus.NotImplemented;
                        result.Message = "Component 型を解決できません: "
                            + condition.Component;
                        return;
                    }
                    count = SceneQuery.CountComponents(
                        scene, componentType, condition.NamePattern);
                    subject = "Component「" + condition.Component + "」";
                    break;
                }
                case "child_of":
                {
                    count = SceneQuery.CountChildren(
                        scene, condition.ParentPattern, condition.NamePattern);
                    subject = "子 GameObject（親: " + condition.ParentPattern
                        + " / 子: " + condition.NamePattern + "）";
                    break;
                }
                default:
                    result.Status = ConditionStatus.NotImplemented;
                    result.Message = "STRUCTURE の check が未対応です: " + condition.Check;
                    return;
            }

            double expected = condition.Value is double ? (double)condition.Value : 1.0;
            string op = string.IsNullOrEmpty(condition.Operator) ? ">=" : condition.Operator;
            result.CurrentValue = count.ToString();
            if (Compare((double)count, op, expected))
            {
                result.Status = ConditionStatus.Pass;
                result.Message = string.IsNullOrEmpty(condition.Description)
                    ? "条件を満たしています。"
                    : condition.Description;
            }
            else
            {
                result.Status = ConditionStatus.Fail;
                result.Message = "未達成: "
                    + (string.IsNullOrEmpty(condition.Description)
                        ? subject
                        : condition.Description)
                    + "（現在: " + count + " / 必要: " + op + " "
                    + FormatValue(expected) + "）";
            }
        }

        private static string DescribeSelector(ConditionData condition)
        {
            string text = "";
            if (!string.IsNullOrEmpty(condition.NamePattern))
            {
                text += "名前パターン: " + condition.NamePattern;
            }
            if (!string.IsNullOrEmpty(condition.Tag))
            {
                if (text.Length > 0)
                {
                    text += " / ";
                }
                text += "タグ: " + condition.Tag;
            }
            return text.Length > 0 ? text : "指定なし";
        }

        // ---------------- Component 型の解決 ----------------

        private static readonly Dictionary<string, Type> _componentTypeCache =
            new Dictionary<string, Type>();

        /// <summary>
        /// Component 型名（短い名前または完全名）から Type を解決する。
        /// ロード済みアセンブリを走査し、UnityEngine 系を優先する。
        /// </summary>
        public static Type ResolveComponentType(string typeName)
        {
            if (string.IsNullOrEmpty(typeName))
            {
                return null;
            }
            Type cached;
            if (_componentTypeCache.TryGetValue(typeName, out cached))
            {
                return cached;
            }
            Type found = null;
            Assembly[] assemblies = AppDomain.CurrentDomain.GetAssemblies();
            for (int i = 0; i < assemblies.Length && found == null; i++)
            {
                Type[] types;
                try
                {
                    types = assemblies[i].GetTypes();
                }
                catch (ReflectionTypeLoadException ex)
                {
                    types = ex.Types;
                }
                catch (Exception)
                {
                    continue;
                }
                if (types == null)
                {
                    continue;
                }
                for (int j = 0; j < types.Length; j++)
                {
                    Type candidate = types[j];
                    if (candidate == null)
                    {
                        continue;
                    }
                    if (candidate.FullName == typeName || candidate.Name == typeName)
                    {
                        if (typeof(Component).IsAssignableFrom(candidate))
                        {
                            // UnityEngine 名前空間を優先する
                            if (candidate.Namespace != null
                                && candidate.Namespace.StartsWith("UnityEngine"))
                            {
                                found = candidate;
                                break;
                            }
                            if (found == null)
                            {
                                found = candidate;
                            }
                        }
                    }
                }
            }
            _componentTypeCache[typeName] = found;
            return found;
        }

        // ---------------- 比較 ----------------

        public static bool Compare(object actual, string op, object expected)
        {
            if (string.IsNullOrEmpty(op))
            {
                op = "==";
            }
            // ObjectReference: null 判定と名前比較のみ対応
            if (actual is UnityEngine.Object)
            {
                var actualObject = actual as UnityEngine.Object;
                if (expected == null)
                {
                    if (op == "==")
                    {
                        return actualObject == null;
                    }
                    if (op == "!=")
                    {
                        return actualObject != null;
                    }
                    return false;
                }
                if (expected is string)
                {
                    string actualName = actualObject != null ? actualObject.name : "";
                    if (op == "==")
                    {
                        return actualName == (string)expected;
                    }
                    if (op == "!=")
                    {
                        return actualName != (string)expected;
                    }
                    return false;
                }
                return false;
            }
            if (actual is double && expected is double)
            {
                double a = (double)actual;
                double e = (double)expected;
                switch (op)
                {
                    case "==": return Math.Abs(a - e) <= FloatTolerance;
                    case "!=": return Math.Abs(a - e) > FloatTolerance;
                    case ">=": return a >= e;
                    case "<=": return a <= e;
                    case ">": return a > e;
                    case "<": return a < e;
                    default: return false;
                }
            }
            if (actual is bool && expected is bool)
            {
                bool a = (bool)actual;
                bool e = (bool)expected;
                if (op == "==")
                {
                    return a == e;
                }
                if (op == "!=")
                {
                    return a != e;
                }
                return false;
            }
            if (actual is string && expected is string)
            {
                string a = (string)actual;
                string e = (string)expected;
                if (op == "==")
                {
                    return a == e;
                }
                if (op == "!=")
                {
                    return a != e;
                }
                return false;
            }
            // Enum のインデックス（int 的な double）と文字列の列挙名の組み合わせは
            // TryReadProperty 側で数値に寄せているため、ここでは扱わない。
            if (actual is double && expected is string)
            {
                // 数値プロパティと文字列の期待値は比較不能として扱う
                return false;
            }
            if (op == "==")
            {
                return Equals(actual, expected);
            }
            if (op == "!=")
            {
                return !Equals(actual, expected);
            }
            return false;
        }

        public static string FormatValue(object value)
        {
            if (value == null)
            {
                return "null";
            }
            if (value is double)
            {
                double d = (double)value;
                if (d == Math.Floor(d))
                {
                    return ((long)d).ToString();
                }
                return d.ToString("0.####");
            }
            if (value is bool)
            {
                return (bool)value ? "true" : "false";
            }
            if (value is UnityEngine.Object)
            {
                var obj = (UnityEngine.Object)value;
                return obj != null ? obj.name : "null";
            }
            return value.ToString();
        }
    }

    // ------------------------------------------------------------------
    // Scene 内検索の補助
    // ------------------------------------------------------------------

    public static class SceneQuery
    {
        /// <summary>アクティブ Scene 内の全 GameObject（非アクティブ含む）。</summary>
        public static List<GameObject> AllGameObjects(Scene scene)
        {
            var result = new List<GameObject>();
            if (!scene.IsValid())
            {
                return result;
            }
            GameObject[] roots = scene.GetRootGameObjects();
            for (int i = 0; i < roots.Length; i++)
            {
                CollectRecursive(roots[i], result);
            }
            return result;
        }

        private static void CollectRecursive(GameObject go, List<GameObject> result)
        {
            result.Add(go);
            Transform transform = go.transform;
            for (int i = 0; i < transform.childCount; i++)
            {
                CollectRecursive(transform.GetChild(i).gameObject, result);
            }
        }

        public static bool NameMatches(string name, string pattern)
        {
            if (string.IsNullOrEmpty(pattern))
            {
                return true;
            }
            try
            {
                return Regex.IsMatch(name ?? "", pattern);
            }
            catch (ArgumentException)
            {
                // 不正な正規表現は完全一致として扱う
                return name == pattern;
            }
        }

        public static List<GameObject> FindGameObjects(Scene scene, string namePattern, string tag)
        {
            var result = new List<GameObject>();
            var all = AllGameObjects(scene);
            for (int i = 0; i < all.Count; i++)
            {
                GameObject go = all[i];
                if (!NameMatches(go.name, namePattern))
                {
                    continue;
                }
                if (!string.IsNullOrEmpty(tag))
                {
                    bool tagOk = false;
                    try
                    {
                        tagOk = go.CompareTag(tag);
                    }
                    catch (Exception)
                    {
                        tagOk = go.tag == tag;
                    }
                    if (!tagOk)
                    {
                        continue;
                    }
                }
                result.Add(go);
            }
            return result;
        }

        public static GameObject FindGameObject(Scene scene, string namePattern, string tag)
        {
            var matches = FindGameObjects(scene, namePattern, tag);
            return matches.Count > 0 ? matches[0] : null;
        }

        public static Component FindComponent(Scene scene, Type componentType, string namePattern)
        {
            var all = AllGameObjects(scene);
            for (int i = 0; i < all.Count; i++)
            {
                if (!NameMatches(all[i].name, namePattern))
                {
                    continue;
                }
                Component component = all[i].GetComponent(componentType);
                if (component != null)
                {
                    return component;
                }
            }
            return null;
        }

        public static int CountComponents(Scene scene, Type componentType, string namePattern)
        {
            int count = 0;
            var all = AllGameObjects(scene);
            for (int i = 0; i < all.Count; i++)
            {
                if (!NameMatches(all[i].name, namePattern))
                {
                    continue;
                }
                Component[] components = all[i].GetComponents(componentType);
                count += components.Length;
            }
            return count;
        }

        /// <summary>親パターンに一致する GameObject の子孫で、
        /// 子パターンに一致するものの数を数える。</summary>
        public static int CountChildren(Scene scene, string parentPattern, string childPattern)
        {
            int count = 0;
            var parents = FindGameObjects(scene, parentPattern, "");
            for (int i = 0; i < parents.Count; i++)
            {
                var descendants = new List<GameObject>();
                Transform transform = parents[i].transform;
                for (int j = 0; j < transform.childCount; j++)
                {
                    CollectRecursive(transform.GetChild(j).gameObject, descendants);
                }
                for (int j = 0; j < descendants.Count; j++)
                {
                    if (NameMatches(descendants[j].name, childPattern))
                    {
                        count++;
                    }
                }
            }
            return count;
        }
    }
}
