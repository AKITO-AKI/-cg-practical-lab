// CG PRACTICAL LAB (Unity) - 学習進捗のローカル保存。
//
// 設計方針（Blender 編 core/progress.py と同一）:
// - 進捗は学習者の PC 内に JSON で保存する。クラウド・AI 接続は必須にしない。
// - 保存先はユーザーの Documents/CG_Practical_Lab/progress_unity.json
//   （v0.1.2 で変更。After Effects 編とフォルダを統一し、ファイル名で
//   ホストが分かるようにした。AE 編の progress.json とは別ファイル）。
//   旧保存先はプロジェクトの Library/CgPracticalLab/progress.json だったが、
//   Library は Unity が再生成する作業フォルダで、削除されると進捗も
//   消えてしまうため移した。旧ファイルが残っている場合は初回読み込み時に
//   自動で新保存先へ移行し、旧ファイルは progress.json.migrated に
//   リネームする（内容は消さない）。
// - 保存のたびに直近3世代のバックアップ（progress_unity.json.bak1〜bak3、
//   bak1 が最新）を回す。進捗ファイルが壊れていた場合は最新バックアップ
//   から自動復旧し、復旧したことをログとガイド画面の表示で知らせる。
// - 状態は NOT_STARTED / IN_PROGRESS / CLEARED の3値。
// - 試行回数と Clear 日時を記録する。
// - 形式: { schema_version, course_id, host, lab_version, unity_version,
//   updated_at, lessons: { <lessonId>: { status, modules: {...} } } }
//   schema_version の無い旧形式ファイルも読める（読み込み時に補う）。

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

        /// <summary>教材のバージョン（ガイド画面の表示と進捗ファイルに使う）。</summary>
        public const string LabVersion = "v0.1.2";

        public const string ProgressFileName = "progress_unity.json";
        public const string LegacyProgressFileName = "progress.json";
        public const int BackupGenerations = 3;

        private const int SchemaVersion = 1;
        private const string CourseId = "cg_practical_lab";
        private const string HostId = "unity";
        private const string DataFolderName = "CG_Practical_Lab";

        private static Dictionary<string, object> _cache;

        /// <summary>
        /// 直近の読み込みで起きた移行・復旧のお知らせ（ガイド画面の表示用）。
        /// 何も起きていなければ空文字。
        /// </summary>
        public static string LastLoadNotice { get; private set; } = "";

        public static void ClearLastLoadNotice()
        {
            LastLoadNotice = "";
        }

        // ---------------- 保存先 ----------------

        /// <summary>進捗ファイルの保存先（Documents/CG_Practical_Lab/ 配下）。</summary>
        public static string GetProgressPath()
        {
            string directory = Path.Combine(GetDocumentsDirectory(), DataFolderName);
            Directory.CreateDirectory(directory);
            return Path.Combine(directory, ProgressFileName);
        }

        /// <summary>旧保存先（v0.1.1 以前: プロジェクトの Library/CgPracticalLab/）。</summary>
        public static string GetLegacyProgressPath()
        {
            // Application.dataPath は "<project>/Assets" を指す
            string projectRoot = Path.GetFullPath(
                Path.Combine(Application.dataPath, ".."));
            return Path.Combine(
                projectRoot, "Library", "CgPracticalLab", LegacyProgressFileName);
        }

        /// <summary>バックアップファイルのパス（generation は 1〜3、1 が最新）。</summary>
        public static string GetBackupPath(int generation)
        {
            return GetProgressPath() + ".bak" + generation;
        }

        private static string GetDocumentsDirectory()
        {
            string documents = Environment.GetFolderPath(
                Environment.SpecialFolder.MyDocuments);
            if (!string.IsNullOrEmpty(documents))
            {
                return documents;
            }
            string userProfile = Environment.GetFolderPath(
                Environment.SpecialFolder.UserProfile);
            if (!string.IsNullOrEmpty(userProfile))
            {
                return Path.Combine(userProfile, "Documents");
            }
            // 最後の手段（通常はここに来ない）
            return Application.persistentDataPath;
        }

        // ---------------- 読み書き ----------------

        public static Dictionary<string, object> Load()
        {
            if (_cache != null)
            {
                return _cache;
            }
            string path = GetProgressPath();
            Dictionary<string, object> data;
            if (File.Exists(path))
            {
                if (TryReadProgressFile(path, out data))
                {
                    _cache = Normalize(data);
                    return _cache;
                }
                // 壊れている場合はバックアップから復旧する
                _cache = RecoverFromBackupOrLegacy(path);
                return _cache;
            }
            // 新保存先が無い場合は旧保存先からの移行を試みる
            _cache = MigrateFromLegacyIfPresent();
            return _cache;
        }

        public static void Save(Dictionary<string, object> data)
        {
            if (data == null)
            {
                data = Load();
            }
            Normalize(data);
            data["updated_at"] = DateTime.UtcNow.ToString(
                "o", CultureInfo.InvariantCulture);
            string path = GetProgressPath();
            RotateBackups(path);
            string tmpPath = path + ".tmp";
            File.WriteAllText(tmpPath, MiniJson.Serialize(data));
            if (File.Exists(path))
            {
                File.Delete(path);
            }
            File.Move(tmpPath, path);
            _cache = data;
        }

        public static void ResetAll()
        {
            _cache = EmptyProgress();
            Save(_cache);
        }

        // ---------------- 移行・復旧 ----------------

        /// <summary>
        /// 旧保存先（Library 配下）に進捗があれば新保存先へ移行する。
        /// 移行後は旧ファイルを .migrated にリネームする（消さない）。
        /// 旧ファイルが無い・読めない場合は空の進捗で開始する。
        /// </summary>
        private static Dictionary<string, object> MigrateFromLegacyIfPresent()
        {
            string legacyPath = GetLegacyProgressPath();
            if (!File.Exists(legacyPath))
            {
                return EmptyProgress();
            }
            Dictionary<string, object> data;
            if (!TryReadProgressFile(legacyPath, out data))
            {
                Debug.LogWarning(
                    "[CG PRACTICAL LAB] 旧保存先の進捗ファイルが読めなかったため、"
                    + "新しい進捗で開始します: " + legacyPath);
                LastLoadNotice =
                    "旧保存先の進捗ファイルが壊れていたため、新しい進捗で開始しました。";
                return EmptyProgress();
            }
            data = Normalize(data);
            Save(data);
            string renamed = RenameMigratedLegacyFile(legacyPath);
            LastLoadNotice =
                "進捗の保存先が変わったため、旧保存先（Library）から移行しました。"
                + "新しい保存先: " + GetProgressPath();
            Debug.Log(
                "[CG PRACTICAL LAB] 進捗を旧保存先から移行しました: "
                + legacyPath + " -> " + GetProgressPath()
                + (renamed != null ? "（旧ファイルは " + renamed + " にリネーム）" : ""));
            return data;
        }

        private static string RenameMigratedLegacyFile(string legacyPath)
        {
            try
            {
                string target = legacyPath + ".migrated";
                if (File.Exists(target))
                {
                    target = legacyPath + ".migrated-"
                        + DateTime.Now.ToString("yyyyMMddHHmmss", CultureInfo.InvariantCulture);
                }
                File.Move(legacyPath, target);
                return target;
            }
            catch (Exception ex)
            {
                // リネームできなくても移行自体は完了している（新保存先が優先される）
                Debug.LogWarning(
                    "[CG PRACTICAL LAB] 旧進捗ファイルのリネームに失敗しました"
                    + "（移行は完了しています）: " + ex.Message);
                return null;
            }
        }

        /// <summary>
        /// 壊れた進捗ファイルを、最新バックアップ → 旧保存先 → 空 の順で復旧する。
        /// 壊れたファイルは .corrupt にリネームして残す（原因確認用）。
        /// </summary>
        private static Dictionary<string, object> RecoverFromBackupOrLegacy(string path)
        {
            Dictionary<string, object> data;
            for (int generation = 1; generation <= BackupGenerations; generation++)
            {
                string backupPath = GetBackupPath(generation);
                if (File.Exists(backupPath) && TryReadProgressFile(backupPath, out data))
                {
                    data = Normalize(data);
                    MoveCorruptFileAside(path);
                    Save(data);
                    LastLoadNotice =
                        "進捗ファイルが壊れていたため、バックアップ（"
                        + ProgressFileName + ".bak" + generation
                        + "）から復旧しました。";
                    Debug.LogWarning(
                        "[CG PRACTICAL LAB] 進捗ファイルをバックアップから復旧しました: "
                        + backupPath);
                    return data;
                }
            }
            string legacyPath = GetLegacyProgressPath();
            if (File.Exists(legacyPath) && TryReadProgressFile(legacyPath, out data))
            {
                data = Normalize(data);
                MoveCorruptFileAside(path);
                Save(data);
                LastLoadNotice =
                    "進捗ファイルが壊れていたため、旧保存先（Library）の進捗から"
                    + "復旧しました。";
                Debug.LogWarning(
                    "[CG PRACTICAL LAB] 進捗ファイルを旧保存先から復旧しました: "
                    + legacyPath);
                return data;
            }
            MoveCorruptFileAside(path);
            LastLoadNotice =
                "進捗ファイルが壊れており、バックアップからも復旧できませんでした。"
                + "新しい進捗で開始します。";
            Debug.LogWarning(
                "[CG PRACTICAL LAB] 進捗ファイルを復旧できませんでした: " + path);
            return EmptyProgress();
        }

        private static void MoveCorruptFileAside(string path)
        {
            try
            {
                string target = path + ".corrupt";
                if (File.Exists(target))
                {
                    File.Delete(target);
                }
                File.Move(path, target);
            }
            catch (Exception)
            {
                // 退避できなくても復旧処理は続ける（上書きで置き換わる）
            }
        }

        /// <summary>
        /// 保存前に直近3世代のバックアップを回す（bak1 が最新）。
        /// 現在の進捗ファイルが読めない（壊れている）場合は、壊れた内容で
        /// バックアップを上書きしないよう回転を止める。
        /// </summary>
        private static void RotateBackups(string path)
        {
            if (!File.Exists(path))
            {
                return;
            }
            Dictionary<string, object> current;
            if (!TryReadProgressFile(path, out current))
            {
                return;
            }
            try
            {
                for (int generation = BackupGenerations; generation >= 2; generation--)
                {
                    string from = GetBackupPath(generation - 1);
                    string to = GetBackupPath(generation);
                    if (File.Exists(to))
                    {
                        File.Delete(to);
                    }
                    if (File.Exists(from))
                    {
                        File.Move(from, to);
                    }
                }
                File.Copy(path, GetBackupPath(1), true);
            }
            catch (Exception ex)
            {
                // バックアップに失敗しても保存自体は続ける
                Debug.LogWarning(
                    "[CG PRACTICAL LAB] 進捗のバックアップに失敗しました: " + ex.Message);
            }
        }

        // ---------------- 読み取り・検証 ----------------

        /// <summary>
        /// 進捗ファイルを読む。JSON として壊れている、または進捗形式でない
        /// 場合は false を返す（例外は投げない）。
        /// MiniJson は途中まで読める入力でも部分的な結果を返すことがあるため、
        /// 括弧の対応が最後まで取れていることも合わせて確認する。
        /// </summary>
        private static bool TryReadProgressFile(
            string path, out Dictionary<string, object> data)
        {
            data = null;
            try
            {
                string json = File.ReadAllText(path);
                if (string.IsNullOrEmpty(json) || !IsBalancedJsonObject(json))
                {
                    return false;
                }
                var loaded = MiniJson.Parse(json) as Dictionary<string, object>;
                if (loaded == null || JsonMap.GetDict(loaded, "lessons") == null)
                {
                    return false;
                }
                data = loaded;
                return true;
            }
            catch (Exception)
            {
                return false;
            }
        }

        /// <summary>
        /// 文字列リテラルを除いた括弧 {} [] の対応が取れていて、
        /// 全体が1つの JSON オブジェクトになっているかを確認する
        /// （途中で切れたファイルの検出用）。
        /// </summary>
        private static bool IsBalancedJsonObject(string json)
        {
            int depth = 0;
            bool inString = false;
            bool escaped = false;
            bool closedAtEnd = false;
            for (int i = 0; i < json.Length; i++)
            {
                char c = json[i];
                if (inString)
                {
                    if (escaped)
                    {
                        escaped = false;
                    }
                    else if (c == '\\')
                    {
                        escaped = true;
                    }
                    else if (c == '"')
                    {
                        inString = false;
                    }
                    continue;
                }
                if (c == '"')
                {
                    inString = true;
                }
                else if (c == '{' || c == '[')
                {
                    if (depth == 0 && closedAtEnd)
                    {
                        return false; // オブジェクトの後ろに余分な内容がある
                    }
                    depth++;
                }
                else if (c == '}' || c == ']')
                {
                    depth--;
                    if (depth < 0)
                    {
                        return false;
                    }
                    if (depth == 0)
                    {
                        closedAtEnd = true;
                    }
                }
                else if (depth == 0 && closedAtEnd
                    && c != ' ' && c != '\t' && c != '\n' && c != '\r')
                {
                    return false;
                }
            }
            return depth == 0 && closedAtEnd && !inString;
        }

        /// <summary>
        /// 読み込んだ進捗に不足フィールドを補う。
        /// schema_version の無い旧形式ファイルはここで現行形式にそろう。
        /// </summary>
        private static Dictionary<string, object> Normalize(
            Dictionary<string, object> data)
        {
            if (data == null)
            {
                return EmptyProgress();
            }
            double version;
            if (!JsonMap.TryGetNumber(data, "schema_version", out version))
            {
                data["schema_version"] = (double)SchemaVersion;
            }
            data["course_id"] = CourseId;
            data["host"] = HostId;
            data["lab_version"] = LabVersion;
            data["unity_version"] = Application.unityVersion;
            if (JsonMap.GetDict(data, "lessons") == null)
            {
                data["lessons"] = new Dictionary<string, object>();
            }
            return data;
        }

        private static Dictionary<string, object> EmptyProgress()
        {
            return new Dictionary<string, object>
            {
                { "schema_version", (double)SchemaVersion },
                { "course_id", CourseId },
                { "host", HostId },
                { "lab_version", LabVersion },
                { "unity_version", Application.unityVersion },
                { "updated_at", null },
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
