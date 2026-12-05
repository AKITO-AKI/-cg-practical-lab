# Unity 編の検証記録

## 実機コンパイルエラーと修正（2026-12-05）

- 利用者の Unity 6.3 実機で初回コンパイル時に CS0266 が2件発生した
  （ProgressStore.cs 125行・151行）。
  - 原因: `JsonMap.GetDict` の戻り値型が `IDictionary<string, object>`
    だったのに対し、`ProgressStore.LessonEntry` / `ModuleEntry` は
    `Dictionary<string, object>` を返す宣言で GetDict の結果を直接
    return していた（暗黙変換不可）。
  - 修正: MiniJson のパーサが生成する辞書は常に
    `Dictionary<string, object>` であるため、GetDict の戻り値型を
    `Dictionary<string, object>` に絞り込み、実装を `as` キャスト＋
    null フォールバックに変更した（LessonData.cs）。
    IDictionary 変数への代入は暗黙のアップキャストで従来どおり可能。
  - 監査: Editor フォルダ全6ファイルの GetDict / GetList / GetString /
    GetBool / TryGetNumber / MiniJson.Parse の全呼び出し箇所を走査し、
    同種の型不一致が他に無いことを確認した。
  - 検証: .NET SDK 8.0.404 で UnityEngine / UnityEditor の使用 API 分の
    スタブを用意し、Editor フォルダ全6ファイルをスタブ相手にコンパイル
    → **0 エラー / 0 警告**（生成 DLL に ProgressStore / LessonData /
    MiniJson / ValidatorEngine / LessonLoader / PracticalLabWindow /
    PracticeSceneUtility の各型が含まれることも確認）。
    スタブは検証用ハーネス側のみのもので、パッケージ側コードは
    弱めていない。
  - 反映先: 本体パッケージ、リリース同梱コピー
    （release/.../02_Unity/ のフォルダ版と .tgz 両方）、
    リリース zip を再構築済み。

## 検証環境の制約（正直な範囲）

- 作成環境に Unity 本体は無い（実機コンパイルは 2026-12-05 に利用者環境で
  初回実施され、上記 CS0266 の検出・修正に至った。動作確認は引き続き
  デモプレイ工程で実施）。
- 当初は C# コンパイラも環境に無かったが、後に .NET SDK 8.0.404 を
  導入し、上記のとおりスタブ相手のコンパイル検証を実施済み。
- 以下の機械的チェックと手動整合性確認も併せて実施した。

## 機械的チェック（実施済み）

- `tests/check_cs_balance.py`: 状態機械でコメント・文字列・文字リテラルを
  読み飛ばしながら括弧バランスを検証。全6ファイルとも深度 0 で正常終了。
  （正規表現ベースの簡易チェックは文字リテラル内の記号で誤検出したため、
  状態機械方式に切り替えて再検証した）
- 名前空間: 全ファイル `CG.PracticalLab.Editor` で統一。
- クラス名とファイル名の一致: `PracticalLabWindow : EditorWindow` が
  PracticalLabWindow.cs にあることを確認（EditorWindow はファイル名一致が
  Unity の要件）。その他のクラスもファイル名と一致させている。
- Blender 固有概念の混入チェック: `bpy`、`bl_info`、`Nパネル`、
  `Outliner` 等の文字列が無いことを走査で確認。
- package.json / asmdef が JSON として妥当で、名前が
  `com.cg-practical-lab.unity` / `CG.PracticalLab.Editor` であることを確認。
- Lesson JSON（catalog + UN-00〜36）は変換ツールの検証で
  番号付き 280件 + Summary 37件 + 補足演習 10件、ID 一意・連番・
  全 JSON パース可能を確認済み。

## 手動整合性確認（実施済み）

- 対象は Unity 6.3 LTS（確定：2026-12-05 本人決定）。使用 API は
  Unity 6.3 / 2022.3 の双方に存在するものに限定した
  （EditorWindow、AssetDatabase、SerializedObject/SerializedProperty、
  EditorPrefs、Undo、SceneManager 等）。
- SerializedProperty の型分岐（Integer/Float/Boolean/String/Enum/
  ObjectReference）と、Enum の期待値（文字列なら列挙名、数値なら
  インデックス）の扱いをコード上で突き合わせた。
- 進捗データの構造は Blender 編 core/progress.py と同じ
  （lessons → modules → status/attempts/cleared_at/last_attempt_at/manual）。
- 判定の総合優先順位（FAIL > MANUAL_PENDING > NOT_IMPLEMENTED > PASS）は
  Blender 編 validators/engine.py と一致させた。

## 未検証（実機で確認が必要）

- Unity Editor 上でのコンパイルエラー有無
  （CS0266 は修正済み・スタブコンパイルで 0 エラー確認済み。
  実機での再コンパイル確認は未実施）
- ウィンドウの描画・レイアウト（特に日本語ラベルの折り返し）
- AssetDatabase による `Packages/com.cg-practical-lab.unity/Lessons/...`
  パスの解決（ローカルパッケージ配置時）
- UN-30-04 / UN-31-01 / UN-10-07 の STRUCTURE 自動判定の実挙動
- 進捗 JSON の保存・復元（ドメインリロードまたぎ）
- PL_Practice の作成・リセットと Undo の挙動

実機確認は、利用者のデモプレイ工程で最初に行う想定。
問題が出た場合は該当ファイル単位で修正する。
