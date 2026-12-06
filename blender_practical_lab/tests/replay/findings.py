"""既知の不整合・カバー不可 Module のレジストリ。

ハーネスが検出した不整合（pre_pass / post_fail / check_fail /
engine_fail）のうち、ここに登録済みのものは「既知の不整合」として
報告する（ハーネスの失敗にはしない）。未登録の不整合は新規発見として
ハーネスを失敗させる。修正判断は統括側が行うため、ここには事実と
理由だけを記録する。

カバー不可 Module は理由コード付きで登録する。理由コード:
- EXTERNAL_APP: Blender 外のアプリ（Unity 等）の操作・確認が本質
- NO_STATE: 状態変化が無く、機械的な到達状態 assert が作れない
- RENDER_VISUAL: レンダー結果の目視評価そのものが本質で、
  スタブの近似レンダーでは裏付けにならない
"""

# module_id -> {finding_kind: 説明}
KNOWN_FINDINGS = {
    "BL-00-02": {
        "pre_pass": "意図的な pre_pass。バージョン条件は環境属性であり、"
                    "アドオンが動いている時点でインストール済みが証明"
                    "される。入手経路の確認は MANUAL が担う。"
                    "（2026-12-06 v0.1.2: 他の pre_pass 8件は"
                    "observed_transition 条件と選択履歴条件で解消済み）",
    },
}

# module_id -> (理由コード, 説明)
UNCOVERED = {
    "BL-31-01": ("EXTERNAL_APP", "Blender と Unity の座標系比較が本質で、"
                 "Unity 側の表示確認をスタブで再現できない。"),
    "BL-31-02": ("EXTERNAL_APP", "Unity への FBX Import と Scene 配置が"
                 "本質で、Unity 操作をスタブで再現できない。"),
    "BL-31-03": ("EXTERNAL_APP", "Unity 側の Scale Factor・向き調整が"
                 "本質で、Unity 操作をスタブで再現できない。"),
    "BL-31-04": ("EXTERNAL_APP", "Unity の Rig タブでの Avatar 作成が"
                 "本質で、Unity 操作をスタブで再現できない。"),
    "BL-31-05": ("EXTERNAL_APP", "Unity の Humanoid/Generic 対応付け"
                 "（Configure）が本質で、Unity 操作をスタブで再現できない。"),
    "BL-31-06": ("EXTERNAL_APP", "Unity の Animation Clip 範囲・Loop Time"
                 "設定が本質で、Unity 操作をスタブで再現できない。"),
    "BL-31-07": ("EXTERNAL_APP", "Unity 側の Material 確認・Extract が"
                 "本質で、Unity 操作をスタブで再現できない。"),
    "BL-31-08": ("EXTERNAL_APP", "Unity の Animator Controller 作成と"
                 "Play 再生確認が本質で、Unity 操作をスタブで再現できない。"),
    "BL-31-SUMMARY": ("EXTERNAL_APP", "Unity 上での最終確認が達成条件で、"
                      "Unity 操作をスタブで再現できない。"),
    "BL-32-08": ("EXTERNAL_APP", "出荷前チェックと FBX 書き出しは Blender"
                 "側で実行できるが、達成条件の最終確認が Unity への"
                 "取り込み・表示・配置であり、スタブで再現できない。"),
    "BL-32-SUMMARY": ("EXTERNAL_APP", "Blender 上の組み立てと書き出しは"
                      "実行できるが、達成条件の最終確認が Unity の Scene"
                      "での成立確認であり、スタブで再現できない。"),
}

# ハーネスの数値結果には現れないが、実機・設計上の観察として報告する事項
# (module_id, 説明)
ANALYTICAL_NOTES = [
    ("BL-00-01",
     "選択履歴は watcher が「選択中＋アクティブ」を記録するため、"
     "Cube はクリック前でもアクティブとして履歴に入る（Camera/Light と"
     "確認ボタンは操作必須のため Module 全体は適用前 FAIL になる）。"
     "また check_button_pressed は判定が確認ボタン経由でしか走らない"
     "ため、評価時点では常に合格する（判定の入口そのものが条件）。"),
    ("BL-01-02",
     "実機 Blender の起動直後は Cube が選択済み＋アクティブのため、"
     "require_selected 付きでも操作前から合格し得る。スタブの初期状態"
     "（未選択・アクティブのみ）では FAIL→PASS が検証できるが、実機の"
     "初回起動状態では条件が操作を区別できない。"),
]

# 修正済みの不整合（履歴。ハーネスの判定には使わない）
# v0.1.2 リプレイ検証で見つかった Tier2 不整合7件と解析的観察2件を
# 手順文・判定の修正で解消した（2026-12-06）。
FIXED_FINDINGS = {
    "BL-02-SUMMARY": "STEP3 の投影トグル前提を実際の遷移（軸ビュー終了時は"
                     "平行投影、1回目で透視投影、2回目で平行投影）に"
                     "合わせて手順文を修正。",
    "BL-08-03": "中心（X=0）へのループカットを前処理手順として追加し、"
                "半分削除→ミラー補完→クリッピング確認が成立するよう修正。",
    "BL-09-04": "「細分化後の元の角は5本ポール」の誤りを「元の角は3本の"
                "まま」に修正し、通常頂点（4本）との比較を追加。"
                "MANUAL checklist・説明も併せて修正。",
    "BL-10-01": "初期 Cube の削除を前処理手順として追加し、4種類が各1個"
                "ずつになるよう修正。",
    "BL-10-04": "屋根の回転軸を Z から Y（前後方向）へ修正し、正面で"
                "ひし形断面（棟）ができる手順に修正。",
    "BL-16-01": "画像未設定の Image Texture はマゼンタ表示になる実際の"
                "挙動に合わせて手順文・期待結果を修正。",
    "BL-20-07": "Disconnect（接続解除・追従は残る）→ Clear Parent"
                "（追従が切れる）→ Keep Offset（離れたまま追従）の"
                "3段構成に手順を修正。選択順の説明の誤りも修正。",
    "BL-32-05": "material_slots が割り当て済みスロットのみを数えるよう"
                "エンジンを修正（空スロットでは合格しない）。",
    "BL-30-05": "Armature 存在条件に加え、Armature Modifier による"
                "関連付け条件を追加して判定を強化。",
    "BL-11-06": "（追加発見・同種修正）腕の傾きの回転軸 R > Z は円柱を"
                "その場で回すだけで傾かないため、R > Y に修正。",
}
