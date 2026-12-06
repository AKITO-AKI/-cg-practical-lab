#target aftereffects
#targetengine "cg_practical_lab"
//
// CG PRACTICAL LAB — After Effects ランチャー（v0.1.2）
//
// 本体（CG_Practical_Lab.jsx）を読み込んでパネルを開くだけの
// 薄いランチャーです。管理者権限が無くて ScriptUI Panels
// フォルダへコピーできない環境（学校PCなど）で、
// 「ファイル（File）＞スクリプト（Scripts）＞スクリプトファイル
// を実行（Run Script File）」から本体を開くための入口です。
//
// 本体は次の順で探します:
//   1. このランチャーと同じフォルダの CG_Practical_Lab.jsx
//   2. ドキュメント/CG_Practical_Lab/CG_Practical_Lab.jsx
//   3. 見つからなければファイル選択ダイアログで指定
//
// このランチャー自体を ScriptUI Panels フォルダへ置いた場合は、
// 本体も同じフォルダに置いてください（ドッキング可能パネル
// として開きます）。本体だけを直接実行しても同じように開けます。
//

(function (thisObj) {

    function findMainScript() {
        var candidates = [];
        try {
            var here = new File($.fileName).parent;
            if (here) {
                candidates.push(here.fsName + "/CG_Practical_Lab.jsx");
            }
        } catch (e) { /* 候補を減らして続行 */ }
        try {
            candidates.push(Folder.userDocuments.fsName +
                "/CG_Practical_Lab/CG_Practical_Lab.jsx");
        } catch (e2) { /* 同上 */ }
        for (var i = 0; i < candidates.length; i++) {
            var f = new File(candidates[i]);
            if (f.exists) { return f; }
        }
        var picked = File.openDialog(
            "CG_Practical_Lab.jsx を選んでください", "*.jsx");
        return picked;
    }

    var mainScript = findMainScript();
    if (!mainScript) {
        alert("CG PRACTICAL LAB 本体（CG_Practical_Lab.jsx）が" +
            "見つかりませんでした。\n" +
            "このランチャーと同じフォルダに本体と Lessons フォルダを" +
            "置いてから、もう一度実行してください。");
        return;
    }

    // ScriptUI Panels 配置時に渡された Panel を本体へ引き継ぐ
    // （直接実行時は this が Panel ではないので何もしない）。
    // 本体側は読み取った直後にこの値を消す。
    try {
        if (typeof Panel !== "undefined" && thisObj instanceof Panel) {
            $.global.CGPL_PANEL_HOST = thisObj;
        }
    } catch (e) { /* パレットとして開く */ }

    $.evalFile(mainScript);

})(this);
