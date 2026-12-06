// CG PRACTICAL LAB (Unity) - 学習進捗のローカル保存。
//
// 設計方針（Blender 編 core/progress.py と同一）:
// - 進捗は学習者の PC 内に JSON で保存する。クラウド・AI 接続は必須にしない。
// - 保存先はプロジェクトの Library/CgPracticalLab/progress.json。
//   Library は Unity が再生成する作業フォルダで、ドメインリロードや
//   Editor 再起動をまたいで保持され、通常はバージョン管理対象外になる。
// - 状態は NOT_STARTED / IN_PROGRESS / CLEARED の3値。
// - 試行回数と Clear 日時を記録する。

using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using UnityEngine;

namespace CG.PracticalLab.Editor
{
    public static class ProgressStore
    {
        public const string NotStarted = "NOT_STARTED";
        public const string InProgress = "IN_PROGRESS";
        public const string Cleared = "CLEARED";

        private const int SchemaVersion = 1;
        private const string CourseId = "cg_practical_lab";

        private static Dictionary<string, object> _cache;

        public static string GetProgressPath()
        {
            // Application.dataPath は "<project>/Assets" を指す
            string projectRoot = Path.GetFullPath(
                Path.Combine(Application.dataPath, ".."));
            string directory = Path.Combine(projectRoot, "Library", "CgPracticalLab");
            Directory.CreateDirectory(directory);
            return Path.Combine(directory, "progress.json");
        }

        // ---------------- 読み書き ----------------

        public static Dictionary<string, object> Load()
        {
            if (_cache != null)
            {
                return _cache;
            }
            Dictionary<string, object> data = EmptyProgress();
            string path = GetProgressPath();
            if (File.Exists(path))
            {
                try
                {
                    string json = File.ReadAllText(path);
                    var loaded = MiniJson.Parse(json) as Dictionary<string, object>;
                    if (loaded != null && loaded.ContainsKey("lessons"))
                    {
                        data = loaded;
                    }
                }
                catch (Exception)
                {
                    // 壊れた進捗ファイルで学習を止めない。空から再開する。
                    data = EmptyProgress();
                }
            }
            _cache = data;
            return _cache;
        }

        public static void Save(Dictionary<string, object> data)
        {
            if (data == null)
            {
                data = Load();
            }
            string path = GetProgressPath();
            string tmpPath = path + ".tmp";
            File.WriteAllText(tmpPath, MiniJson.Serialize(data));
            if (File.Exists(path))
            {
                File.Delete(path);
            }
            File.Move(tmpPath, path);
        }

        public static void ResetAll()
        {
            _cache = EmptyProgress();
            Save(_cache);
        }

        private static Dictionary<string, object> EmptyProgress()
        {
            return new Dictionary<string, object>
            {
                { "schema_version", (double)SchemaVersion },
                { "course_id", CourseId },
                { "unity_version", Application.unityVersion },
                { "lessons", new Dictionary<string, object>() },
            };
        }

        // ---------------- エントリ操作 ----------------

        private static Dictionary<string, object> LessonEntry(
            Dictionary<string, object> data, string lessonId)
        {
            var lessons = JsonMap.GetDict(data, "lessons");
            if (lessons == null)
            {
                lessons = new Dictionary<string, object>();
                data["lessons"] = lessons;
            }
            var entry = JsonMap.GetDict(lessons, lessonId);
            if (entry == null)
            {
                entry = new Dictionary<string, object>
                {
                    { "status", NotStarted },
                    { "modules", new Dictionary<string, object>() },
                };
                lessons[lessonId] = entry;
            }
            return entry;
        }

        private static Dictionary<string, object> ModuleEntry(
            Dictionary<string, object> data, string lessonId, string moduleId)
        {
            var lesson = LessonEntry(data, lessonId);
            var modules = JsonMap.GetDict(lesson, "modules");
            if (modules == null)
            {
                modules = new Dictionary<string, object>();
                lesson["modules"] = modules;
            }
            var entry = JsonMap.GetDict(modules, moduleId);
            if (entry == null)
            {
                entry = new Dictionary<string, object>
                {
                    { "status", NotStarted },
                    { "attempts", 0.0 },
                    { "cleared_at", null },
                    { "last_attempt_at", null },
                    { "manual", false },
                };
                modules[moduleId] = entry;
            }
            return entry;
        }

        public static string GetModuleStatus(
            Dictionary<string, object> data, string lessonId, string moduleId)
        {
            if (data == null)
            {
                return NotStarted;
            }
            var lessons = JsonMap.GetDict(data, "lessons");
            var lesson = lessons != null ? JsonMap.GetDict(lessons, lessonId) : null;
            var modules = lesson != null ? JsonMap.GetDict(lesson, "modules") : null;
            var module = modules != null ? JsonMap.GetDict(modules, moduleId) : null;
            if (module == null)
            {
                return NotStarted;
            }
            return JsonMap.GetString(module, "status", NotStarted);
        }

        /// <summary>
        /// 学習進捗が1件でも記録されているか（初回スタート画面の判定用）。
        /// Module の状態が未着手以外、または試行回数が1以上なら「進捗あり」。
        /// </summary>
        public static bool HasAnyProgress(Dictionary<string, object> data)
        {
            if (data == null)
            {
                return false;
            }
            var lessons = JsonMap.GetDict(data, "lessons");
            if (lessons == null)
            {
                return false;
            }
            foreach (var lessonPair in lessons)
            {
                var lesson = lessonPair.Value as IDictionary<string, object>;
                var modules = lesson != null ? JsonMap.GetDict(lesson, "modules") : null;
                if (modules == null)
                {
                    continue;
                }
                foreach (var modulePair in modules)
                {
                    var module = modulePair.Value as IDictionary<string, object>;
                    if (module == null)
                    {
                        continue;
                    }
                    if (JsonMap.GetString(module, "status", NotStarted) != NotStarted)
                    {
                        return true;
                    }
                    double attempts;
                    if (JsonMap.TryGetNumber(module, "attempts", out attempts)
                        && attempts > 0)
                    {
                        return true;
                    }
                }
            }
            return false;
        }

        public static string GetLessonStatus(Dictionary<string, object> data, string lessonId)
        {
            if (data == null)
            {
                return NotStarted;
            }
            var lessons = JsonMap.GetDict(data, "lessons");
            var lesson = lessons != null ? JsonMap.GetDict(lessons, lessonId) : null;
            if (lesson == null)
            {
                return NotStarted;
            }
            return JsonMap.GetString(lesson, "status", NotStarted);
        }

        /// <summary>
        /// 「確認する」1回分の試行を記録する。cleared=True なら Clear を確定。
        /// allModuleIds は Lesson 完了判定のために Lesson 内の全 Module ID を渡す。
        /// </summary>
        public static void RecordAttempt(
            Dictionary<string, object> data, string lessonId, string moduleId,
            bool cleared, bool manual, IList<string> allModuleIds)
        {
            var entry = ModuleEntry(data, lessonId, moduleId);
            string now = DateTime.UtcNow.ToString("o", CultureInfo.InvariantCulture);
            double attempts;
            if (!JsonMap.TryGetNumber(entry, "attempts", out attempts))
            {
                attempts = 0.0;
            }
            entry["attempts"] = attempts + 1.0;
            entry["last_attempt_at"] = now;
            if (cleared)
            {
                entry["status"] = Cleared;
                entry["cleared_at"] = now;
                entry["manual"] = manual;
            }
            else if (JsonMap.GetString(entry, "status", NotStarted) != Cleared)
            {
                entry["status"] = InProgress;
            }
            UpdateLessonStatus(data, lessonId, allModuleIds);
            Save(data);
        }

        /// <summary>Module の状態を直接設定する（「やり直す」用）。</summary>
        public static void SetModuleStatus(
            Dictionary<string, object> data, string lessonId, string moduleId,
            string status, IList<string> allModuleIds)
        {
            var entry = ModuleEntry(data, lessonId, moduleId);
            entry["status"] = status;
            UpdateLessonStatus(data, lessonId, allModuleIds);
            Save(data);
        }

        private static void UpdateLessonStatus(
            Dictionary<string, object> data, string lessonId, IList<string> allModuleIds)
        {
            var lesson = LessonEntry(data, lessonId);
            var modules = JsonMap.GetDict(lesson, "modules");
            if (modules == null || modules.Count == 0)
            {
                return;
            }
            bool anyStarted = false;
            bool allCleared = allModuleIds != null && allModuleIds.Count > 0;
            if (allCleared)
            {
                for (int i = 0; i < allModuleIds.Count; i++)
                {
                    if (GetModuleStatus(data, lessonId, allModuleIds[i]) != Cleared)
                    {
                        allCleared = false;
                        break;
                    }
                }
            }
            foreach (var pair in modules)
            {
                var module = pair.Value as IDictionary<string, object>;
                if (module != null
                    && JsonMap.GetString(module, "status", NotStarted) != NotStarted)
                {
                    anyStarted = true;
                    break;
                }
            }
            if (allCleared)
            {
                lesson["status"] = Cleared;
            }
            else if (anyStarted)
            {
                if (JsonMap.GetString(lesson, "status", NotStarted) != Cleared)
                {
                    lesson["status"] = InProgress;
                }
            }
        }
    }
}
