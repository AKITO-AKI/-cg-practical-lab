using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace CgPracticalLab.Core
{
    /// <summary>
    /// カリキュラムデータ（hub_app/data/curriculum.json と同形式）のモデルと索引。
    /// 進捗の集計・検証に使う「Module ID → 領域・種別」の索引もここで作る。
    /// </summary>
    public sealed class CurriculumData
    {
        [JsonPropertyName("course_id")]
        public string CourseId { get; set; }

        [JsonPropertyName("domains")]
        public List<DomainData> Domains { get; set; } = new List<DomainData>();
    }

    public sealed class DomainData
    {
        [JsonPropertyName("key")]
        public string Key { get; set; }

        [JsonPropertyName("prefix")]
        public string Prefix { get; set; }

        [JsonPropertyName("name")]
        public string Name { get; set; }

        [JsonPropertyName("lessons")]
        public List<LessonData> Lessons { get; set; } = new List<LessonData>();
    }

    public sealed class LessonData
    {
        [JsonPropertyName("id")]
        public string Id { get; set; }

        [JsonPropertyName("title")]
        public string Title { get; set; }

        [JsonPropertyName("objective")]
        public string Objective { get; set; }

        [JsonPropertyName("modules")]
        public List<ModuleData> Modules { get; set; } = new List<ModuleData>();
    }

    public sealed class ModuleData
    {
        [JsonPropertyName("id")]
        public string Id { get; set; }

        [JsonPropertyName("title")]
        public string Title { get; set; }

        [JsonPropertyName("objective")]
        public string Objective { get; set; }

        /// <summary>"numbered" / "summary" / "ex" のいずれか。</summary>
        [JsonPropertyName("kind")]
        public string Kind { get; set; }

        [JsonPropertyName("judgment")]
        public List<string> Judgment { get; set; } = new List<string>();

        [JsonPropertyName("steps")]
        public int Steps { get; set; }

        /// <summary>目安時間（分）。変換データでは未設定（null）のことがある。</summary>
        [JsonPropertyName("estimated_minutes")]
        public int? EstimatedMinutes { get; set; }
    }

    /// <summary>Module 1件分の索引情報。</summary>
    public sealed class ModuleInfo
    {
        public string DomainKey;
        public string LessonId;
        public string Kind;
        public ModuleData Module;
    }

    public sealed class CurriculumIndex
    {
        public CurriculumData Data { get; private set; }
        public Dictionary<string, ModuleInfo> Modules { get; private set; }

        /// <summary>進捗率の分母（番号付き + Summary。補足演習 EX は含めない）。</summary>
        public int DenominatorTotal { get; private set; }

        /// <summary>補足演習（EX）の総数。</summary>
        public int ExTotal { get; private set; }

        public int LessonTotal { get; private set; }

        public static CurriculumIndex Build(CurriculumData data)
        {
            var index = new CurriculumIndex
            {
                Data = data,
                Modules = new Dictionary<string, ModuleInfo>(StringComparer.Ordinal),
            };
            foreach (var domain in data.Domains)
            {
                index.LessonTotal += domain.Lessons.Count;
                foreach (var lesson in domain.Lessons)
                {
                    foreach (var module in lesson.Modules)
                    {
                        index.Modules[module.Id] = new ModuleInfo
                        {
                            DomainKey = domain.Key,
                            LessonId = lesson.Id,
                            Kind = module.Kind,
                            Module = module,
                        };
                        if (module.Kind == "ex")
                        {
                            index.ExTotal += 1;
                        }
                        else
                        {
                            index.DenominatorTotal += 1;
                        }
                    }
                }
            }
            return index;
        }

        public static CurriculumIndex FromJson(string json)
        {
            var data = JsonSerializer.Deserialize<CurriculumData>(json);
            if (data == null || data.Domains == null)
            {
                throw new InvalidOperationException("カリキュラムデータを読み込めませんでした。");
            }
            return Build(data);
        }
    }
}
