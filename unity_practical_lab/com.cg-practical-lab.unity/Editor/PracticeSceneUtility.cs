// CG PRACTICAL LAB (Unity) - 練習環境（Practice）の隔離ユーティリティ。
//
// 設計方針（Blender 編 operators/scene_factory.py と同一の考え方）:
// - 練習は専用の Root GameObject「PL_Practice」の配下だけで行い、
//   学習者の既存 GameObject には一切触れない。
// - Lesson ごとに「PL_Practice/<Lesson ID>」という子 GameObject を
//   練習エリアとし、リセットはその中身だけを初期状態に戻す。
// - 作成・削除は Undo に登録し、学習者が取り消せるようにする。

using UnityEditor;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace CG.PracticalLab.Editor
{
    public static class PracticeSceneUtility
    {
        public const string RootName = "PL_Practice";

        /// <summary>練習用 Root GameObject を取得する（無ければ作成）。</summary>
        public static GameObject EnsurePracticeRoot()
        {
            GameObject root = FindPracticeRoot();
            if (root != null)
            {
                return root;
            }
            root = new GameObject(RootName);
            Undo.RegisterCreatedObjectUndo(root, "Create PL Practice Root");
            SceneManager.MoveGameObjectToScene(root, SceneManager.GetActiveScene());
            return root;
        }

        /// <summary>練習用 Root GameObject を探す（作成はしない）。</summary>
        public static GameObject FindPracticeRoot()
        {
            Scene scene = SceneManager.GetActiveScene();
            if (!scene.IsValid())
            {
                return null;
            }
            GameObject[] roots = scene.GetRootGameObjects();
            for (int i = 0; i < roots.Length; i++)
            {
                if (roots[i].name == RootName)
                {
                    return roots[i];
                }
            }
            return null;
        }

        /// <summary>Lesson 専用の練習エリアを取得する（無ければ作成）。</summary>
        public static GameObject EnsureLessonArea(string lessonId)
        {
            GameObject root = EnsurePracticeRoot();
            Transform existing = root.transform.Find(lessonId);
            if (existing != null)
            {
                return existing.gameObject;
            }
            var area = new GameObject(lessonId);
            Undo.RegisterCreatedObjectUndo(area, "Create PL Practice Area");
            area.transform.SetParent(root.transform, false);
            return area;
        }

        /// <summary>Lesson の練習エリアを探す（作成はしない）。</summary>
        public static GameObject FindLessonArea(string lessonId)
        {
            GameObject root = FindPracticeRoot();
            if (root == null)
            {
                return null;
            }
            Transform area = root.transform.Find(lessonId);
            return area != null ? area.gameObject : null;
        }

        /// <summary>
        /// Lesson の練習エリアを再構築する（初期状態に戻す）。
        /// エリア自体（PL_Practice/&lt;Lesson ID&gt;）を削除して作り直すため、
        /// 中身だけでなくエリアに付いた変更（移動・Component 追加等）も消える。
        /// エリアが存在しない場合は新規作成する。PL_Practice の外側には触れない。
        /// 削除・作成は Undo に登録されるので、Ctrl+Z で取り消せる。
        /// </summary>
        public static GameObject RebuildLessonArea(string lessonId)
        {
            GameObject area = FindLessonArea(lessonId);
            if (area != null)
            {
                Undo.DestroyObjectImmediate(area);
            }
            return EnsureLessonArea(lessonId);
        }

        /// <summary>
        /// Lesson の練習エリアの中身だけをリセットする。
        /// エリア自体と PL_Practice の外側には一切触れない。
        /// エリアが存在しない場合は false を返す。
        /// </summary>
        public static bool ResetLessonArea(string lessonId)
        {
            GameObject area = FindLessonArea(lessonId);
            if (area == null)
            {
                return false;
            }
            // 子を後ろから削除する（削除でインデックスがずれるため）
            for (int i = area.transform.childCount - 1; i >= 0; i--)
            {
                GameObject child = area.transform.GetChild(i).gameObject;
                Undo.DestroyObjectImmediate(child);
            }
            EditorUtility.SetDirty(area);
            return true;
        }
    }
}
