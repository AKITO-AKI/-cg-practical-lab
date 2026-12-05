// CG PRACTICAL LAB (Unity) - Lesson データモデルと JSON 基盤。
//
// カリキュラムデータ（Lessons/*.json）は Blender 編と共通のスキーマで、
// UI や判定コードから分離されている。本ファイルはその読み込み用モデルと、
// 依存パッケージなしで動くための小さな JSON パーサ/シリアライザ
// （MiniJson）を提供する。
//
// JsonUtility を使わない理由: Clear条件の "value" が bool / 数値 / 文字列と
// 型を持ち回るため、固定スキーマ前提の JsonUtility では表現できない。
// MiniJson は Dictionary<string, object> / List<object> / string /
// double / bool / null へ変換する。

using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace CG.PracticalLab.Editor
{
    // ------------------------------------------------------------------
    // データモデル
    // ------------------------------------------------------------------

    public sealed class CatalogLessonEntry
    {
        public string Id = "";
        public string File = "";
        public string Title = "";
    }

    public sealed class LessonCatalog
    {
        public string CourseId = "";
        public string Title = "";
        public string Version = "";
        public string Description = "";
        public readonly List<CatalogLessonEntry> Lessons = new List<CatalogLessonEntry>();
    }

    /// <summary>
    /// 手順の「操作先」定義。ガイドの「操作先を表示」ボタンが対象を
    /// 選択・表示するために使う。無い手順では null。
    /// Kind:
    ///   "object"    … Scene 内の GameObject（Name は名前パターン）
    ///   "inspector" … Component を持つ GameObject（Component は型名、
    ///                 Name は対象 GameObject の名前パターン。省略時は
    ///                 Component を持つ最初の GameObject）
    ///   "asset"     … Project 内の Asset（Path が Assets/... パス、
    ///                 無ければ Name で検索して Ping する）
    /// </summary>
    public sealed class FocusData
    {
        public string Kind = "";
        public string Name = "";
        public string Component = "";
        public string Path = "";
    }

    public sealed class StepData
    {
        public string Instruction = "";
        public string ExpectedAction = "";
        public string Hint = "";
        /// <summary>操作場所（例: 「Hierarchy」「Inspector > Light」）。無ければ空。</summary>
        public string Location = "";
        /// <summary>操作先定義。無ければ null。</summary>
        public FocusData Focus;
    }

    public sealed class ConditionData
    {
        public string Type = "";
        public string Target = "";
        public string Property = "";
        public string Operator = "==";
        /// <summary>bool / double / string / null のいずれか。</summary>
        public object Value;
        public string Description = "";
        public readonly List<string> Checklist = new List<string>();
        // STRUCTURE 用
        public string Check = "";
        public string Component = "";
        public string NamePattern = "";
        public string Tag = "";
        public string ParentPattern = "";
    }

    public sealed class ModuleData
    {
        public string Id = "";
        public string LessonId = "";
        public string Title = "";
        public string Objective = "";
        public string Explanation = "";
        public readonly List<string> Prerequisites = new List<string>();
        public readonly List<StepData> Steps = new List<StepData>();
        public readonly List<ConditionData> ClearConditions = new List<ConditionData>();
        public string RetryPolicy = "";
        public bool AllowManualCompletion = true;
        public string Notes = "";
        public bool HasEstimatedMinutes;
        public int EstimatedMinutes;
        public string SourceJudgment = "";
        public bool Supplementary;
        public string DataStatus = "";
    }

    public sealed class LessonData
    {
        public string LessonId = "";
        public string Title = "";
        public string Objective = "";
        public readonly List<string> Prerequisites = new List<string>();
        public readonly List<ModuleData> Modules = new List<ModuleData>();

        public ModuleData FindModule(string moduleId)
        {
            for (int i = 0; i < Modules.Count; i++)
            {
                if (Modules[i].Id == moduleId)
                {
                    return Modules[i];
                }
            }
            return null;
        }
    }

    // ------------------------------------------------------------------
    // Dictionary からのマッピング補助
    // ------------------------------------------------------------------

    public static class JsonMap
    {
        public static string GetString(IDictionary<string, object> dict, string key, string fallback)
        {
            object value;
            if (dict != null && dict.TryGetValue(key, out value) && value is string)
            {
                return (string)value;
            }
            return fallback;
        }

        public static bool GetBool(IDictionary<string, object> dict, string key, bool fallback)
        {
            object value;
            if (dict != null && dict.TryGetValue(key, out value) && value is bool)
            {
                return (bool)value;
            }
            return fallback;
        }

        public static bool TryGetNumber(IDictionary<string, object> dict, string key, out double number)
        {
            number = 0.0;
            object value;
            if (dict != null && dict.TryGetValue(key, out value) && value is double)
            {
                number = (double)value;
                return true;
            }
            return false;
        }

        public static List<object> GetList(IDictionary<string, object> dict, string key)
        {
            object value;
            if (dict != null && dict.TryGetValue(key, out value) && value is List<object>)
            {
                return (List<object>)value;
            }
            return new List<object>();
        }

        public static Dictionary<string, object> GetDict(IDictionary<string, object> dict, string key)
        {
            object value;
            if (dict != null && dict.TryGetValue(key, out value))
            {
                // MiniJson のパーサが生成する辞書は常に Dictionary<string, object>
                // なので、as キャストで安全に具体型へ絞り込める。
                // Dictionary 以外の IDictionary 実装が入っていた場合は null を返す。
                return value as Dictionary<string, object>;
            }
            return null;
        }

        public static List<string> GetStringList(IDictionary<string, object> dict, string key)
        {
            var result = new List<string>();
            foreach (object item in GetList(dict, key))
            {
                if (item is string)
                {
                    result.Add((string)item);
                }
            }
            return result;
        }
    }

    // ------------------------------------------------------------------
    // Lesson JSON → モデル変換
    // ------------------------------------------------------------------

    public static class LessonJsonMapper
    {
        public static LessonCatalog ParseCatalog(string json)
        {
            var root = MiniJson.Parse(json) as IDictionary<string, object>;
            var catalog = new LessonCatalog();
            if (root == null)
            {
                return catalog;
            }
            catalog.CourseId = JsonMap.GetString(root, "course_id", "");
            catalog.Title = JsonMap.GetString(root, "title", "");
            catalog.Version = JsonMap.GetString(root, "version", "");
            catalog.Description = JsonMap.GetString(root, "description", "");
            foreach (object item in JsonMap.GetList(root, "lessons"))
            {
                var entryDict = item as IDictionary<string, object>;
                if (entryDict == null)
                {
                    continue;
                }
                var entry = new CatalogLessonEntry();
                entry.Id = JsonMap.GetString(entryDict, "id", "");
                entry.File = JsonMap.GetString(entryDict, "file", "");
                entry.Title = JsonMap.GetString(entryDict, "title", "");
                catalog.Lessons.Add(entry);
            }
            return catalog;
        }

        public static LessonData ParseLesson(string json)
        {
            var root = MiniJson.Parse(json) as IDictionary<string, object>;
            if (root == null)
            {
                return null;
            }
            var lesson = new LessonData();
            lesson.LessonId = JsonMap.GetString(root, "lesson_id", "");
            lesson.Title = JsonMap.GetString(root, "title", "");
            lesson.Objective = JsonMap.GetString(root, "objective", "");
            lesson.Prerequisites.AddRange(JsonMap.GetStringList(root, "prerequisites"));
            foreach (object item in JsonMap.GetList(root, "modules"))
            {
                var moduleDict = item as IDictionary<string, object>;
                if (moduleDict == null)
                {
                    continue;
                }
                lesson.Modules.Add(ParseModule(moduleDict));
            }
            return lesson;
        }

        private static ModuleData ParseModule(IDictionary<string, object> dict)
        {
            var module = new ModuleData();
            module.Id = JsonMap.GetString(dict, "id", "");
            module.LessonId = JsonMap.GetString(dict, "lesson_id", "");
            module.Title = JsonMap.GetString(dict, "title", "");
            module.Objective = JsonMap.GetString(dict, "objective", "");
            module.Explanation = JsonMap.GetString(dict, "explanation", "");
            module.Prerequisites.AddRange(JsonMap.GetStringList(dict, "prerequisites"));
            module.RetryPolicy = JsonMap.GetString(dict, "retry_policy", "");
            module.AllowManualCompletion = JsonMap.GetBool(dict, "allow_manual_completion", true);
            module.Notes = JsonMap.GetString(dict, "notes", "");
            module.SourceJudgment = JsonMap.GetString(dict, "source_judgment", "");
            module.Supplementary = JsonMap.GetBool(dict, "supplementary", false);
            module.DataStatus = JsonMap.GetString(dict, "data_status", "");
            double minutes;
            if (JsonMap.TryGetNumber(dict, "estimated_minutes", out minutes))
            {
                module.HasEstimatedMinutes = true;
                module.EstimatedMinutes = (int)minutes;
            }
            foreach (object item in JsonMap.GetList(dict, "steps"))
            {
                var stepDict = item as IDictionary<string, object>;
                if (stepDict == null)
                {
                    continue;
                }
                var step = new StepData();
                step.Instruction = JsonMap.GetString(stepDict, "instruction", "");
                step.ExpectedAction = JsonMap.GetString(stepDict, "expected_action", "");
                step.Hint = JsonMap.GetString(stepDict, "hint", "");
                step.Location = JsonMap.GetString(stepDict, "location", "");
                var focusDict = JsonMap.GetDict(stepDict, "focus");
                if (focusDict != null)
                {
                    var focus = new FocusData();
                    focus.Kind = JsonMap.GetString(focusDict, "kind", "");
                    focus.Name = JsonMap.GetString(focusDict, "name", "");
                    focus.Component = JsonMap.GetString(focusDict, "component", "");
                    focus.Path = JsonMap.GetString(focusDict, "path", "");
                    step.Focus = focus;
                }
                module.Steps.Add(step);
            }
            foreach (object item in JsonMap.GetList(dict, "clear_conditions"))
            {
                var condDict = item as IDictionary<string, object>;
                if (condDict == null)
                {
                    continue;
                }
                module.ClearConditions.Add(ParseCondition(condDict));
            }
            return module;
        }

        private static ConditionData ParseCondition(IDictionary<string, object> dict)
        {
            var condition = new ConditionData();
            condition.Type = JsonMap.GetString(dict, "type", "");
            condition.Target = JsonMap.GetString(dict, "target", "");
            condition.Property = JsonMap.GetString(dict, "property", "");
            condition.Operator = JsonMap.GetString(dict, "operator", "==");
            condition.Description = JsonMap.GetString(dict, "description", "");
            condition.Check = JsonMap.GetString(dict, "check", "");
            condition.Component = JsonMap.GetString(dict, "component", "");
            condition.NamePattern = JsonMap.GetString(dict, "name_pattern", "");
            condition.Tag = JsonMap.GetString(dict, "tag", "");
            condition.ParentPattern = JsonMap.GetString(dict, "parent_pattern", "");
            object value;
            if (dict.TryGetValue("value", out value))
            {
                condition.Value = value;
            }
            condition.Checklist.AddRange(JsonMap.GetStringList(dict, "checklist"));
            return condition;
        }
    }

    // ------------------------------------------------------------------
    // MiniJson: 依存のない JSON パーサ / シリアライザ
    // Parse の戻り値: Dictionary<string, object> / List<object> /
    //                 string / double / bool / null
    // ------------------------------------------------------------------

    public static class MiniJson
    {
        public static object Parse(string json)
        {
            if (string.IsNullOrEmpty(json))
            {
                return null;
            }
            int index = 0;
            object result = ParseValue(json, ref index);
            return result;
        }

        public static string Serialize(object value)
        {
            var builder = new StringBuilder();
            WriteValue(builder, value, 0);
            return builder.ToString();
        }

        // ---------------- Parser ----------------

        private static void SkipWhitespace(string json, ref int index)
        {
            while (index < json.Length)
            {
                char c = json[index];
                if (c == ' ' || c == '\t' || c == '\n' || c == '\r')
                {
                    index++;
                }
                else
                {
                    break;
                }
            }
        }

        private static object ParseValue(string json, ref int index)
        {
            SkipWhitespace(json, ref index);
            if (index >= json.Length)
            {
                return null;
            }
            char c = json[index];
            if (c == '{')
            {
                return ParseObject(json, ref index);
            }
            if (c == '[')
            {
                return ParseArray(json, ref index);
            }
            if (c == '"')
            {
                return ParseString(json, ref index);
            }
            if (c == 't' || c == 'f')
            {
                return ParseLiteral(json, ref index);
            }
            if (c == 'n')
            {
                // null
                index += 4;
                return null;
            }
            return ParseNumber(json, ref index);
        }

        private static Dictionary<string, object> ParseObject(string json, ref int index)
        {
            var result = new Dictionary<string, object>();
            index++; // '{'
            SkipWhitespace(json, ref index);
            if (index < json.Length && json[index] == '}')
            {
                index++;
                return result;
            }
            while (index < json.Length)
            {
                SkipWhitespace(json, ref index);
                string key = ParseString(json, ref index);
                SkipWhitespace(json, ref index);
                if (index < json.Length && json[index] == ':')
                {
                    index++;
                }
                object value = ParseValue(json, ref index);
                result[key] = value;
                SkipWhitespace(json, ref index);
                if (index < json.Length && json[index] == ',')
                {
                    index++;
                    continue;
                }
                if (index < json.Length && json[index] == '}')
                {
                    index++;
                }
                break;
            }
            return result;
        }

        private static List<object> ParseArray(string json, ref int index)
        {
            var result = new List<object>();
            index++; // '['
            SkipWhitespace(json, ref index);
            if (index < json.Length && json[index] == ']')
            {
                index++;
                return result;
            }
            while (index < json.Length)
            {
                result.Add(ParseValue(json, ref index));
                SkipWhitespace(json, ref index);
                if (index < json.Length && json[index] == ',')
                {
                    index++;
                    continue;
                }
                if (index < json.Length && json[index] == ']')
                {
                    index++;
                }
                break;
            }
            return result;
        }

        private static string ParseString(string json, ref int index)
        {
            var builder = new StringBuilder();
            index++; // opening quote
            while (index < json.Length)
            {
                char c = json[index++];
                if (c == '"')
                {
                    break;
                }
                if (c == '\\' && index < json.Length)
                {
                    char esc = json[index++];
                    switch (esc)
                    {
                        case '"': builder.Append('"'); break;
                        case '\\': builder.Append('\\'); break;
                        case '/': builder.Append('/'); break;
                        case 'b': builder.Append('\b'); break;
                        case 'f': builder.Append('\f'); break;
                        case 'n': builder.Append('\n'); break;
                        case 'r': builder.Append('\r'); break;
                        case 't': builder.Append('\t'); break;
                        case 'u':
                            if (index + 4 <= json.Length)
                            {
                                string hex = json.Substring(index, 4);
                                int code;
                                if (int.TryParse(hex, NumberStyles.HexNumber,
                                        CultureInfo.InvariantCulture, out code))
                                {
                                    builder.Append((char)code);
                                }
                                index += 4;
                            }
                            break;
                        default:
                            builder.Append(esc);
                            break;
                    }
                }
                else
                {
                    builder.Append(c);
                }
            }
            return builder.ToString();
        }

        private static object ParseLiteral(string json, ref int index)
        {
            if (index + 4 <= json.Length && json.Substring(index, 4) == "true")
            {
                index += 4;
                return true;
            }
            if (index + 5 <= json.Length && json.Substring(index, 5) == "false")
            {
                index += 5;
                return false;
            }
            return null;
        }

        private static object ParseNumber(string json, ref int index)
        {
            int start = index;
            while (index < json.Length)
            {
                char c = json[index];
                if ((c >= '0' && c <= '9') || c == '-' || c == '+' || c == '.' || c == 'e' || c == 'E')
                {
                    index++;
                }
                else
                {
                    break;
                }
            }
            string text = json.Substring(start, index - start);
            double number;
            if (double.TryParse(text, NumberStyles.Float, CultureInfo.InvariantCulture, out number))
            {
                return number;
            }
            return null;
        }

        // ---------------- Serializer ----------------

        private static void WriteValue(StringBuilder builder, object value, int indent)
        {
            if (value == null)
            {
                builder.Append("null");
                return;
            }
            if (value is string)
            {
                WriteString(builder, (string)value);
                return;
            }
            if (value is bool)
            {
                builder.Append((bool)value ? "true" : "false");
                return;
            }
            if (value is IDictionary<string, object>)
            {
                WriteObject(builder, (IDictionary<string, object>)value, indent);
                return;
            }
            if (value is IDictionary)
            {
                var converted = new Dictionary<string, object>();
                foreach (DictionaryEntry entry in (IDictionary)value)
                {
                    converted[Convert.ToString(entry.Key, CultureInfo.InvariantCulture)] = entry.Value;
                }
                WriteObject(builder, converted, indent);
                return;
            }
            if (value is IEnumerable)
            {
                WriteArray(builder, (IEnumerable)value, indent);
                return;
            }
            if (value is double || value is float || value is int || value is long)
            {
                double number = Convert.ToDouble(value, CultureInfo.InvariantCulture);
                if (number == Math.Floor(number) && !double.IsInfinity(number))
                {
                    builder.Append(((long)number).ToString(CultureInfo.InvariantCulture));
                }
                else
                {
                    builder.Append(number.ToString("R", CultureInfo.InvariantCulture));
                }
                return;
            }
            WriteString(builder, Convert.ToString(value, CultureInfo.InvariantCulture));
        }

        private static void WriteObject(StringBuilder builder, IDictionary<string, object> dict, int indent)
        {
            builder.Append('{');
            bool first = true;
            foreach (KeyValuePair<string, object> pair in dict)
            {
                if (!first)
                {
                    builder.Append(',');
                }
                first = false;
                builder.Append('\n');
                builder.Append(new string(' ', (indent + 1) * 2));
                WriteString(builder, pair.Key);
                builder.Append(": ");
                WriteValue(builder, pair.Value, indent + 1);
            }
            if (!first)
            {
                builder.Append('\n');
                builder.Append(new string(' ', indent * 2));
            }
            builder.Append('}');
        }

        private static void WriteArray(StringBuilder builder, IEnumerable items, int indent)
        {
            builder.Append('[');
            bool first = true;
            foreach (object item in items)
            {
                if (!first)
                {
                    builder.Append(',');
                }
                first = false;
                builder.Append('\n');
                builder.Append(new string(' ', (indent + 1) * 2));
                WriteValue(builder, item, indent + 1);
            }
            if (!first)
            {
                builder.Append('\n');
                builder.Append(new string(' ', indent * 2));
            }
            builder.Append(']');
        }

        private static void WriteString(StringBuilder builder, string value)
        {
            builder.Append('"');
            foreach (char c in value)
            {
                switch (c)
                {
                    case '"': builder.Append("\\\""); break;
                    case '\\': builder.Append("\\\\"); break;
                    case '\b': builder.Append("\\b"); break;
                    case '\f': builder.Append("\\f"); break;
                    case '\n': builder.Append("\\n"); break;
                    case '\r': builder.Append("\\r"); break;
                    case '\t': builder.Append("\\t"); break;
                    default:
                        if (c < ' ')
                        {
                            builder.Append("\\u");
                            builder.Append(((int)c).ToString("x4", CultureInfo.InvariantCulture));
                        }
                        else
                        {
                            builder.Append(c);
                        }
                        break;
                }
            }
            builder.Append('"');
        }
    }
}
