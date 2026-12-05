using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;

namespace CgPracticalLab.Core
{
    /// <summary>Module 1件分の進捗。</summary>
    public sealed class ProgressEntry
    {
        public string Status = "NOT_STARTED"; // NOT_STARTED / IN_PROGRESS / CLEARED
        public int Attempts;
        public string ClearedAt; // ISO 8601 文字列（無い場合は null）
        public bool Manual;
    }

    /// <summary>領域ごとの集計結果。</summary>
    public sealed class DomainStats
    {
        public int Total;       // 分母（番号付き + Summary）
        public int Cleared;
        public int InProgress;
        public int ExTotal;
        public int ExCleared;

        public int Percent
        {
            get { return Total == 0 ? 0 : (int)Math.Round(100.0 * Cleared / Total); }
        }
    }

    /// <summary>
    /// 3ホストの progress.json の読み込みと統合。
    /// 形式は2種類ある（統合アプリ hub_app と同じ扱い）:
    ///   (A) Blender / Unity / AE 現行: { lessons: { &lt;lessonId&gt;: { modules:
    ///       { &lt;moduleId&gt;: { status, attempts, cleared_at, manual } } } } }
    ///   (B) AE 旧形式 / 統合書き出し: { modules: { &lt;moduleId&gt;: {...} } }
    /// 統合ルールも hub_app と同一: 状態の進んでいる方
    /// （CLEARED &gt; IN_PROGRESS &gt; NOT_STARTED）を優先し、同順位なら
    /// 試行回数が多い方、さらに同点なら cleared_at が新しい方を採用する。
    /// カリキュラムに存在しない Module ID は取り込まない。
    /// </summary>
    public sealed class ProgressStore
    {
        private static readonly Dictionary<string, int> StatusRank =
            new Dictionary<string, int>(StringComparer.Ordinal)
            {
                { "NOT_STARTED", 0 },
                { "IN_PROGRESS", 1 },
                { "CLEARED", 2 },
            };

        private readonly CurriculumIndex _index;
        private readonly Dictionary<string, ProgressEntry> _modules =
            new Dictionary<string, ProgressEntry>(StringComparer.Ordinal);

        /// <summary>読み込んだファイルの一覧（表示用）。</summary>
        public List<LoadedFile> LoadedFiles { get; private set; } = new List<LoadedFile>();

        public sealed class LoadedFile
        {
            public string DomainKey;
            public string Path;
            public bool Found;
            public DateTime? LastWriteTime;
            public string Error;
        }

        public ProgressStore(CurriculumIndex index)
        {
            _index = index;
        }

        public string StatusOf(string moduleId)
        {
            ProgressEntry entry;
            return _modules.TryGetValue(moduleId, out entry) ? entry.Status : "NOT_STARTED";
        }

        public ProgressEntry EntryOf(string moduleId)
        {
            ProgressEntry entry;
            return _modules.TryGetValue(moduleId, out entry) ? entry : null;
        }

        /// <summary>
        /// progress.json 1ファイルを読み込んで統合する。
        /// ファイルが無い場合は LoadedFiles に Found=false で記録して正常終了。
        /// </summary>
        public void LoadFile(string domainKey, string path)
        {
            var record = new LoadedFile { DomainKey = domainKey, Path = path };
            LoadedFiles.Add(record);
            if (string.IsNullOrEmpty(path) || !File.Exists(path))
            {
                record.Found = false;
                return;
            }
            record.Found = true;
            try
            {
                record.LastWriteTime = File.GetLastWriteTime(path);
                string json = File.ReadAllText(path);
                MergeJson(json);
            }
            catch (Exception ex)
            {
                record.Error = ex.Message;
            }
        }

        /// <summary>JSON 文字列を取り込んで統合する（テストからも使う）。</summary>
        public void MergeJson(string json)
        {
            var entries = ExtractEntries(json);
            foreach (var pair in entries)
            {
                if (!_index.Modules.ContainsKey(pair.Key))
                {
                    continue; // カリキュラムに無い ID は取り込まない
                }
                ProgressEntry existing;
                _modules.TryGetValue(pair.Key, out existing);
                _modules[pair.Key] = MergeEntry(existing, pair.Value);
            }
        }

        /// <summary>形式A・Bの両方から { moduleId: entry } のフラットな表を作る。</summary>
        public static Dictionary<string, ProgressEntry> ExtractEntries(string json)
        {
            var result = new Dictionary<string, ProgressEntry>(StringComparer.Ordinal);
            using (var doc = JsonDocument.Parse(json))
            {
                var root = doc.RootElement;
                if (root.ValueKind != JsonValueKind.Object)
                {
                    return result;
                }
                JsonElement lessons;
                JsonElement modules;
                if (root.TryGetProperty("lessons", out lessons) && lessons.ValueKind == JsonValueKind.Object)
                {
                    foreach (var lesson in lessons.EnumerateObject())
                    {
                        JsonElement mods;
                        if (lesson.Value.ValueKind == JsonValueKind.Object &&
                            lesson.Value.TryGetProperty("modules", out mods) &&
                            mods.ValueKind == JsonValueKind.Object)
                        {
                            foreach (var module in mods.EnumerateObject())
                            {
                                result[module.Name] = ParseEntry(module.Value);
                            }
                        }
                    }
                }
                else if (root.TryGetProperty("modules", out modules) && modules.ValueKind == JsonValueKind.Object)
                {
                    foreach (var module in modules.EnumerateObject())
                    {
                        result[module.Name] = ParseEntry(module.Value);
                    }
                }
            }
            return result;
        }

        private static ProgressEntry ParseEntry(JsonElement el)
        {
            var entry = new ProgressEntry();
            if (el.ValueKind != JsonValueKind.Object)
            {
                return entry;
            }
            JsonElement value;
            if (el.TryGetProperty("status", out value) && value.ValueKind == JsonValueKind.String)
            {
                string status = value.GetString();
                entry.Status = StatusRank.ContainsKey(status) ? status : "NOT_STARTED";
            }
            if (el.TryGetProperty("attempts", out value) && value.ValueKind == JsonValueKind.Number)
            {
                int attempts;
                if (value.TryGetInt32(out attempts))
                {
                    entry.Attempts = attempts;
                }
            }
            if (el.TryGetProperty("cleared_at", out value) && value.ValueKind == JsonValueKind.String)
            {
                entry.ClearedAt = value.GetString();
            }
            if (el.TryGetProperty("manual", out value) &&
                (value.ValueKind == JsonValueKind.True || value.ValueKind == JsonValueKind.False))
            {
                entry.Manual = value.GetBoolean();
            }
            return entry;
        }

        /// <summary>hub_app の mergeEntry と同じ優先順位で勝者を決める。</summary>
        public static ProgressEntry MergeEntry(ProgressEntry existing, ProgressEntry incoming)
        {
            if (existing == null)
            {
                return incoming;
            }
            int rankA = RankOf(existing.Status);
            int rankB = RankOf(incoming.Status);
            if (rankB != rankA)
            {
                return rankB > rankA ? incoming : existing;
            }
            if (incoming.Attempts != existing.Attempts)
            {
                return incoming.Attempts > existing.Attempts ? incoming : existing;
            }
            string timeA = existing.ClearedAt ?? "";
            string timeB = incoming.ClearedAt ?? "";
            return string.CompareOrdinal(timeB, timeA) > 0 ? incoming : existing;
        }

        private static int RankOf(string status)
        {
            int rank;
            return status != null && StatusRank.TryGetValue(status, out rank) ? rank : 0;
        }

        /// <summary>領域キーの集計。</summary>
        public DomainStats StatsFor(string domainKey)
        {
            var stats = new DomainStats();
            foreach (var domain in _index.Data.Domains)
            {
                if (domain.Key != domainKey)
                {
                    continue;
                }
                foreach (var lesson in domain.Lessons)
                {
                    foreach (var module in lesson.Modules)
                    {
                        string status = StatusOf(module.Id);
                        if (module.Kind == "ex")
                        {
                            stats.ExTotal += 1;
                            if (status == "CLEARED")
                            {
                                stats.ExCleared += 1;
                            }
                            continue;
                        }
                        stats.Total += 1;
                        if (status == "CLEARED")
                        {
                            stats.Cleared += 1;
                        }
                        else if (status == "IN_PROGRESS")
                        {
                            stats.InProgress += 1;
                        }
                    }
                }
            }
            return stats;
        }

        /// <summary>全領域の合算集計。</summary>
        public DomainStats TotalStats()
        {
            var total = new DomainStats();
            foreach (var domain in _index.Data.Domains)
            {
                var s = StatsFor(domain.Key);
                total.Total += s.Total;
                total.Cleared += s.Cleared;
                total.InProgress += s.InProgress;
                total.ExTotal += s.ExTotal;
                total.ExCleared += s.ExCleared;
            }
            return total;
        }
    }
}
