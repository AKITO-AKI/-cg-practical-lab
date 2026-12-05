// CG PRACTICAL LAB (Unity) - カリキュラムデータの読み込み。
//
// データ配置の方式（決定事項）:
//   Lesson JSON はパッケージ内の Lessons/ フォルダに置き、
//   AssetDatabase 経由で TextAsset として読み込む。
//   パスは "Packages/com.cg-practical-lab.unity/Lessons/<file>" を使う。
//   ローカルパッケージ（Packages/ へコピー、または Package Manager の
//   ローカルパス追加）でも、AssetDatabase はこのパスで解決できる。
//   見つからない場合は FindAssets によるフォールバック検索を行う。
//   StreamingAssets は使わない（Player ではなく Editor 拡張のため、
//   プロジェクトの Assets を汚さず、パッケージと一緒に配布できる方式を採る）。

using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

namespace CG.PracticalLab.Editor
{
    public static class LessonLoader
    {
        public const string PackagePath = "Packages/com.cg-practical-lab.unity";
        public const string LessonsFolder = PackagePath + "/Lessons";

        private static LessonCatalog _catalog;
        private static readonly Dictionary<string, LessonData> _lessonCache =
            new Dictionary<string, LessonData>();

        public static LessonCatalog LoadCatalog()
        {
            if (_catalog != null)
            {
                return _catalog;
            }
            string json = LoadTextAsset(LessonsFolder + "/catalog.json");
            if (string.IsNullOrEmpty(json))
            {
                Debug.LogError("[CG PRACTICAL LAB] catalog.json が見つかりません: "
                    + LessonsFolder + "/catalog.json");
                _catalog = new LessonCatalog();
                return _catalog;
            }
            _catalog = LessonJsonMapper.ParseCatalog(json);
            return _catalog;
        }

        public static LessonData LoadLesson(string lessonId)
        {
            LessonData cached;
            if (_lessonCache.TryGetValue(lessonId, out cached))
            {
                return cached;
            }
            LessonCatalog catalog = LoadCatalog();
            string fileName = lessonId + ".json";
            for (int i = 0; i < catalog.Lessons.Count; i++)
            {
                if (catalog.Lessons[i].Id == lessonId
                    && !string.IsNullOrEmpty(catalog.Lessons[i].File))
                {
                    fileName = catalog.Lessons[i].File;
                    break;
                }
            }
            string json = LoadTextAsset(LessonsFolder + "/" + fileName);
            if (string.IsNullOrEmpty(json))
            {
                Debug.LogError("[CG PRACTICAL LAB] Lesson JSON が見つかりません: "
                    + LessonsFolder + "/" + fileName);
                return null;
            }
            LessonData lesson = LessonJsonMapper.ParseLesson(json);
            if (lesson != null)
            {
                _lessonCache[lessonId] = lesson;
            }
            return lesson;
        }

        /// <summary>全 Lesson を読み込む（全体進捗の集計用）。</summary>
        public static List<LessonData> LoadAllLessons()
        {
            var result = new List<LessonData>();
            LessonCatalog catalog = LoadCatalog();
            for (int i = 0; i < catalog.Lessons.Count; i++)
            {
                LessonData lesson = LoadLesson(catalog.Lessons[i].Id);
                if (lesson != null)
                {
                    result.Add(lesson);
                }
            }
            return result;
        }

        public static void ClearCache()
        {
            _catalog = null;
            _lessonCache.Clear();
        }

        private static string LoadTextAsset(string assetPath)
        {
            var asset = AssetDatabase.LoadAssetAtPath<TextAsset>(assetPath);
            if (asset != null)
            {
                return asset.text;
            }
            // フォールバック: ファイル名で検索し、パッケージ内のものを優先する
            string fileName = assetPath.Substring(assetPath.LastIndexOf('/') + 1);
            string nameWithoutExt = fileName.EndsWith(".json")
                ? fileName.Substring(0, fileName.Length - ".json".Length)
                : fileName;
            string[] guids = AssetDatabase.FindAssets(nameWithoutExt + " t:TextAsset");
            string fallbackText = null;
            for (int i = 0; i < guids.Length; i++)
            {
                string path = AssetDatabase.GUIDToAssetPath(guids[i]);
                if (!path.EndsWith("/" + fileName))
                {
                    continue;
                }
                var found = AssetDatabase.LoadAssetAtPath<TextAsset>(path);
                if (found == null)
                {
                    continue;
                }
                if (path.Contains("cg-practical-lab"))
                {
                    return found.text;
                }
                if (fallbackText == null)
                {
                    fallbackText = found.text;
                }
            }
            return fallbackText;
        }
    }
}
