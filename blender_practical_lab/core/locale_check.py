"""UI 言語・翻訳設定の検出と案内文の生成（bpy 非依存・テスト可能）。

Blender の設定（Preferences > Interface）:
- language: UI 言語（"DEFAULT" / "en_US" / "ja_JP" など）
- use_translate_interface: インターフェースの翻訳
- use_translate_tooltips: ツールチップの翻訳
- use_translate_new_dataname: 新規データ名の翻訳
  （ON だと Cube が「立方体」という名前で作られる）

v0.1.2 では判定が名前非依存になったため、翻訳 ON でもそのまま
進められる。その旨をガイド上部で案内する。ここでは設定値の
plain dict から案内文を決める純粋関数だけを持つ。
bpy からの値取得は view_preferences_dict() が担う（getattr のみ）。
"""

NOTICE_NONE = "none"
NOTICE_INFO = "info"
NOTICE_WARN = "warn"


def view_preferences_dict(view, locale=""):
    """bpy の PreferencesView 相当から plain dict を作る。"""
    def _get(name, default=None):
        try:
            return getattr(view, name, default)
        except Exception:
            return default

    return {
        "language": str(_get("language", "DEFAULT") or "DEFAULT"),
        "use_translate_interface": bool(_get("use_translate_interface", True)),
        "use_translate_tooltips": bool(_get("use_translate_tooltips", True)),
        "use_translate_new_dataname": bool(
            _get("use_translate_new_dataname", True)
        ),
        "locale": str(locale or ""),
    }


def effective_language(prefs):
    """実効言語コードを返す（DEFAULT はロケールから解決）。"""
    prefs = prefs if isinstance(prefs, dict) else {}
    language = str(prefs.get("language") or "DEFAULT")
    if language.upper() == "DEFAULT":
        locale = str(prefs.get("locale") or "")
        return locale or "en_US"
    return language


def is_japanese(language_code):
    return str(language_code or "").lower().startswith("ja")


def is_english(language_code):
    code = str(language_code or "").lower()
    return code.startswith("en") or code == ""


def assess_locale(prefs):
    """設定から案内の要否と文面を決める。

    返り値:
      {"language": 実効言語コード, "is_japanese_ui": bool,
       "translate_new_dataname": bool, "notice_level": "none"/"info"/"warn",
       "title": str, "lines": [str]}
    """
    prefs = prefs if isinstance(prefs, dict) else {}
    language = effective_language(prefs)
    japanese_ui = is_japanese(language)
    dataname_on = bool(prefs.get("use_translate_new_dataname", True))
    interface_on = bool(prefs.get("use_translate_interface", True))

    result = {
        "language": language,
        "is_japanese_ui": japanese_ui,
        "translate_new_dataname": dataname_on,
        "notice_level": NOTICE_NONE,
        "title": "",
        "lines": [],
    }

    if japanese_ui and dataname_on:
        result["notice_level"] = NOTICE_WARN
        result["title"] = "日本語UIで進められます"
        result["lines"] = [
            "「新規データ名の翻訳」がONのため、新しく作るオブジェクト名は"
            "「立方体」のように日本語で表示されます。",
            "判定は名前ではなくオブジェクトの種類（メッシュ／カメラ／"
            "ライト等）で見るので、そのまま進められます。",
            "手順のメニュー名は日英併記してあります"
            "（例：Add（追加）> Mesh（メッシュ）> Cube（立方体））。",
        ]
        return result

    if japanese_ui and interface_on:
        result["notice_level"] = NOTICE_INFO
        result["title"] = "日本語UIで進められます"
        result["lines"] = [
            "メニューは日本語で表示されています。"
            "オブジェクト名は英語（Cube等）のままです。",
            "手順のメニュー名は日英併記してあります"
            "（例：Add（追加）> Mesh（メッシュ）> Cube（立方体））。",
        ]
        return result

    if not is_english(language):
        # 英語・日本語以外の UI（データ名がその言語になる可能性がある）
        result["notice_level"] = NOTICE_INFO
        result["title"] = "UI言語について"
        result["lines"] = [
            "判定はオブジェクト名ではなく種類で見るので、"
            "UI言語が英語以外でもそのまま進められます。",
            "手順のメニュー名は日英併記してあります。",
        ]
        return result

    return result
