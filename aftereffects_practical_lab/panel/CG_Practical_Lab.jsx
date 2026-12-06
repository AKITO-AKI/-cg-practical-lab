#target aftereffects
#targetengine "cg_practical_lab"
//
// CG PRACTICAL LAB — After Effects パネル（ScriptUI） v0.1.2
//
// 初心者向けCG教材システム CG PRACTICAL LAB の After Effects 編。
// Blender 編（Blender アドオン）/ Unity 編（Unity Editor 拡張）と
// 同一の Lesson JSON スキーマを使い、同一の判定セマンティクス
// （STATE / PROPERTY / STRUCTURE / VISUAL / MANUAL）で動作する。
//
// 使い方:
//   A. ドッキング可能パネルとして使う（管理者権限が必要な場合あり）:
//      1. このファイルと Lessons フォルダを、After Effects の
//         Scripts/ScriptUI Panels フォルダへコピーする。
//      2. After Effects を再起動し、ウィンドウ（Window）メニューから
//         「CG_Practical_Lab.jsx」を開く。
//   B. 管理者権限なしで使う（学校PCなど）:
//      1. このファイルと Lessons フォルダを、書き込める場所
//         （デスクトップやドキュメントなど）に置く。
//      2. After Effects の「ファイル（File）＞スクリプト（Scripts）＞
//         スクリプトファイルを実行（Run Script File）」から
//         このファイル（CG_Practical_Lab.jsx）を選ぶ。
//         パレットウィンドウとしてパネルが開く。
//      （同梱の CG_Practical_Lab_Launcher.jsx から開いてもよい）
//
// 注意: 進捗の保存には、環境設定（Preferences）の
//   「スクリプトとエクスプレッション（Scripting & Expressions）」で
//   「スクリプトによるファイルへの書き込みとネットワークへの
//   アクセスを許可（Allow Scripts to Write Files and Access
//   Network）」を有効にする必要がある。オフの場合はパネル上部に
//   警告と直し方が表示される（学習自体は続けられる）。
//
// データの置き場所:
//   - Lesson JSON: このスクリプトと同じフォルダの Lessons/
//     （見つからない場合は Documents/CG_Practical_Lab/Lessons/、
//       それも無ければフォルダ選択ダイアログで指定する）
//   - 進捗 JSON: Documents/CG_Practical_Lab/progress.json
//     （スクリプトを入れ直しても進捗が残るようにするため）
//
// 対応バージョン想定: After Effects 2024 / 2025
// （ExtendScript / ScriptUI の範囲で実装。CEP は使わない）
//

(function (thisObj) {

    // ------------------------------------------------------------------
    // JSON ポリフィル
    // ExtendScript には JSON オブジェクトが無いため、Lesson JSON の
    // 読み込みと進捗 JSON の保存に必要な parse / stringify を自前で持つ。
    // （再帰降下パーサ。入力は本教材のデータファイルのみを想定する）
    // ------------------------------------------------------------------
    var CPL_JSON = (function () {
        function parse(text) {
            var pos = 0;
            var len = text.length;

            function error(msg) {
                throw new Error("JSON parse error at " + pos + ": " + msg);
            }
            function skipWs() {
                while (pos < len) {
                    var c = text.charAt(pos);
                    if (c === " " || c === "\t" || c === "\n" || c === "\r") {
                        pos++;
                    } else {
                        break;
                    }
                }
            }
            function parseValue() {
                skipWs();
                if (pos >= len) { error("unexpected end"); }
                var c = text.charAt(pos);
                if (c === "{") { return parseObject(); }
                if (c === "[") { return parseArray(); }
                if (c === "\"") { return parseString(); }
                if (c === "t") { expect("true"); return true; }
                if (c === "f") { expect("false"); return false; }
                if (c === "n") { expect("null"); return null; }
                return parseNumber();
            }
            function expect(word) {
                if (text.substr(pos, word.length) !== word) {
                    error("expected " + word);
                }
                pos += word.length;
            }
            function parseObject() {
                var obj = {};
                pos++; // {
                skipWs();
                if (text.charAt(pos) === "}") { pos++; return obj; }
                while (true) {
                    skipWs();
                    var key = parseString();
                    skipWs();
                    if (text.charAt(pos) !== ":") { error("expected ':'"); }
                    pos++;
                    obj[key] = parseValue();
                    skipWs();
                    var c = text.charAt(pos);
                    if (c === ",") { pos++; continue; }
                    if (c === "}") { pos++; return obj; }
                    error("expected ',' or '}'");
                }
            }
            function parseArray() {
                var arr = [];
                pos++; // [
                skipWs();
                if (text.charAt(pos) === "]") { pos++; return arr; }
                while (true) {
                    arr.push(parseValue());
                    skipWs();
                    var c = text.charAt(pos);
                    if (c === ",") { pos++; continue; }
                    if (c === "]") { pos++; return arr; }
                    error("expected ',' or ']'");
                }
            }
            function parseString() {
                if (text.charAt(pos) !== "\"") { error("expected string"); }
                pos++;
                var out = "";
                while (pos < len) {
                    var c = text.charAt(pos);
                    if (c === "\"") { pos++; return out; }
                    if (c === "\\") {
                        pos++;
                        var e = text.charAt(pos);
                        if (e === "n") { out += "\n"; }
                        else if (e === "t") { out += "\t"; }
                        else if (e === "r") { out += "\r"; }
                        else if (e === "b") { out += "\b"; }
                        else if (e === "f") { out += "\f"; }
                        else if (e === "u") {
                            var hex = text.substr(pos + 1, 4);
                            out += String.fromCharCode(parseInt(hex, 16));
                            pos += 4;
                        } else {
                            out += e;
                        }
                        pos++;
                        continue;
                    }
                    out += c;
                    pos++;
                }
                error("unterminated string");
            }
            function parseNumber() {
                var start = pos;
                while (pos < len) {
                    var c = text.charAt(pos);
                    if ((c >= "0" && c <= "9") || c === "-" || c === "+" ||
                        c === "." || c === "e" || c === "E") {
                        pos++;
                    } else {
                        break;
                    }
                }
                if (start === pos) { error("invalid number"); }
                return parseFloat(text.substr(start, pos - start));
            }
            var result = parseValue();
            skipWs();
            return result;
        }

        function stringify(value, indent) {
            var pad = (typeof indent === "number") ? indent : 0;
            function spaces(n) {
                var s = "";
                for (var i = 0; i < n; i++) { s += " "; }
                return s;
            }
            function quote(s) {
                var out = "\"";
                for (var i = 0; i < s.length; i++) {
                    var c = s.charAt(i);
                    var code = s.charCodeAt(i);
                    if (c === "\"") { out += "\\\""; }
                    else if (c === "\\") { out += "\\\\"; }
                    else if (c === "\n") { out += "\\n"; }
                    else if (c === "\r") { out += "\\r"; }
                    else if (c === "\t") { out += "\\t"; }
                    else if (code < 0x20) {
                        var hex = code.toString(16);
                        while (hex.length < 4) { hex = "0" + hex; }
                        out += "\\u" + hex;
                    } else {
                        out += c;
                    }
                }
                return out + "\"";
            }
            function dump(v, level) {
                if (v === null || v === undefined) { return "null"; }
                if (typeof v === "number") {
                    return isFinite(v) ? String(v) : "null";
                }
                if (typeof v === "boolean") { return v ? "true" : "false"; }
                if (typeof v === "string") { return quote(v); }
                var i, parts = [];
                if (v instanceof Array) {
                    if (v.length === 0) { return "[]"; }
                    for (i = 0; i < v.length; i++) {
                        parts.push(dump(v[i], level + 1));
                    }
                    if (pad > 0) {
                        return "[\n" + spaces(pad * (level + 1)) +
                            parts.join(",\n" + spaces(pad * (level + 1))) +
                            "\n" + spaces(pad * level) + "]";
                    }
                    return "[" + parts.join(",") + "]";
                }
                var keys = [];
                for (var k in v) {
                    if (v.hasOwnProperty(k) && typeof v[k] !== "function" &&
                        v[k] !== undefined) {
                        keys.push(k);
                    }
                }
                keys.sort();
                if (keys.length === 0) { return "{}"; }
                for (i = 0; i < keys.length; i++) {
                    parts.push(quote(keys[i]) + (pad > 0 ? ": " : ":") +
                        dump(v[keys[i]], level + 1));
                }
                if (pad > 0) {
                    return "{\n" + spaces(pad * (level + 1)) +
                        parts.join(",\n" + spaces(pad * (level + 1))) +
                        "\n" + spaces(pad * level) + "}";
                }
                return "{" + parts.join(",") + "}";
            }
            return dump(value, 0);
        }

        return { parse: parse, stringify: stringify };
    })();

    // ------------------------------------------------------------------
    // 小物ユーティリティ
    // ------------------------------------------------------------------
    function compareValues(actual, operator, expected) {
        if (typeof actual === "number" && typeof expected === "number") {
            var diff = Math.abs(actual - expected);
            var tol = 0.001 + Math.abs(expected) * 0.0001;
            switch (operator) {
                case "==": return diff <= tol;
                case "!=": return diff > tol;
                case ">=": return actual >= expected - tol;
                case "<=": return actual <= expected + tol;
                case ">": return actual > expected + tol;
                case "<": return actual < expected - tol;
            }
            return false;
        }
        switch (operator) {
            case "==": return actual === expected;
            case "!=": return actual !== expected;
            case ">=": return actual >= expected;
            case "<=": return actual <= expected;
            case ">": return actual > expected;
            case "<": return actual < expected;
        }
        return false;
    }

    function readTextFile(file) {
        if (!file || !file.exists) { return null; }
        file.encoding = "UTF-8";
        if (!file.open("r")) { return null; }
        var text = file.read();
        file.close();
        // BOM が残る環境向けに先頭の BOM を除去する
        if (text.length > 0 && text.charCodeAt(0) === 0xFEFF) {
            text = text.substr(1);
        }
        return text;
    }

    // 書き込み結果を理由付きで返す版。進捗保存の失敗を
    // 黙って握りつぶさず、パネルに警告表示するために使う。
    // 戻り値: {ok, reason, detail}
    function writeTextFileResult(file, text) {
        try {
            var parent = file.parent;
            if (parent && !parent.exists) { parent.create(); }
            if (parent && !parent.exists) {
                return { ok: false, reason: "folder_create_failed",
                    detail: "フォルダを作成できませんでした: " +
                        parent.fsName };
            }
            file.encoding = "UTF-8";
            if (!file.open("w")) {
                return { ok: false, reason: "open_failed",
                    detail: file.error ? String(file.error) :
                        "ファイルを開けませんでした" };
            }
            var wrote = file.write(text);
            file.close();
            if (wrote === false) {
                return { ok: false, reason: "write_failed",
                    detail: file.error ? String(file.error) :
                        "書き込みに失敗しました" };
            }
            if (file.error) {
                return { ok: false, reason: "write_failed",
                    detail: String(file.error) };
            }
            return { ok: true, reason: "ok", detail: "" };
        } catch (e) {
            return { ok: false, reason: "exception",
                detail: e.toString() };
        }
    }

    function writeTextFile(file, text) {
        return writeTextFileResult(file, text).ok;
    }

    function nowIso() {
        var d = new Date();
        function p2(n) { return (n < 10 ? "0" : "") + n; }
        function p3(n) {
            return (n < 10 ? "00" : (n < 100 ? "0" : "")) + n;
        }
        return d.getFullYear() + "-" + p2(d.getMonth() + 1) + "-" +
            p2(d.getDate()) + "T" + p2(d.getHours()) + ":" +
            p2(d.getMinutes()) + ":" + p2(d.getSeconds()) + "." +
            p3(d.getMilliseconds());
    }

    // ------------------------------------------------------------------
    // データ配置の解決
    // ------------------------------------------------------------------
    var PANEL_VERSION = "v0.1.2";
    var DATA_FOLDER_NAME = "CG_Practical_Lab";
    var PRACTICE_FOLDER_NAME = "PL_Practice";

    function scriptFolder() {
        try {
            var f = new File($.fileName);
            return f.parent;
        } catch (e) {
            return null;
        }
    }

    function dataRootFolder() {
        return new Folder(Folder.userDocuments.fsName + "/" +
            DATA_FOLDER_NAME);
    }

    var _lessonsFolderCache = null;
    function lessonsFolder() {
        if (_lessonsFolderCache && _lessonsFolderCache.exists) {
            return _lessonsFolderCache;
        }
        var candidates = [];
        var sf = scriptFolder();
        if (sf) { candidates.push(new Folder(sf.fsName + "/Lessons")); }
        candidates.push(new Folder(
            dataRootFolder().fsName + "/Lessons"));
        for (var i = 0; i < candidates.length; i++) {
            var cat = new File(candidates[i].fsName + "/catalog.json");
            if (candidates[i].exists && cat.exists) {
                _lessonsFolderCache = candidates[i];
                return _lessonsFolderCache;
            }
        }
        // 最後の手段: ユーザーに Lessons フォルダを選んでもらう
        var picked = Folder.selectDialog(
            "CG PRACTICAL LAB の Lessons フォルダを選んでください");
        if (picked) {
            _lessonsFolderCache = picked;
            return picked;
        }
        return candidates.length > 0 ? candidates[0] : null;
    }

    function progressFile() {
        return new File(dataRootFolder().fsName + "/progress.json");
    }

    function progressBackupFile() {
        return new File(dataRootFolder().fsName + "/progress.json.bak");
    }

    // ------------------------------------------------------------------
    // 保存まわりの健康状態（書き込み許可の検査・保存失敗・復旧の通知）
    // 「スクリプトによるファイルへの書き込みとネットワークへの
    // アクセスを許可」設定がオフだと、進捗が一切保存できないのに
    // 学習者には何も分からない、という事故を防ぐための仕組み。
    // 検査に失敗してもパネルは開き、学習は続けられる（保存だけが
    // できないことを明示する）。
    // ------------------------------------------------------------------
    var StorageHealth = {
        probe: null,               // 書き込み検査の結果 {ok, reason, prefOff, detail}
        lastSave: null,            // 直近の保存結果 {ok, reason, detail}
        recoveredFromBackup: false,
        loadCorruptNoBackup: false,
        _seq: 0                    // 検査と保存の前後関係を判定する通し番号
    };

    // 「スクリプトによるファイルへの書き込みとネットワークへの
    // アクセスを許可」設定の値。1=許可 / 0=不許可 / null=取得不能。
    // 判定の本命は下の試行書き込みで、こちらは原因の切り分け用。
    function scriptingWritePrefValue() {
        try {
            if (typeof app !== "undefined" && app.preferences &&
                    app.preferences.getPrefAsLong) {
                var v = app.preferences.getPrefAsLong(
                    "Main Pref Section",
                    "Pref_SCRIPTING_FILE_NETWORK_SECURITY");
                return (v === 1) ? 1 : 0;
            }
        } catch (e) { /* 取得できなければ null のまま試行書き込みで判定 */ }
        return null;
    }

    // 試行書き込みの観測結果から合否と原因を決める（純粋関数）。
    // obs: {folderOk, openOk, writeOk, readBackOk, prefValue, errorText}
    function evaluateWriteProbe(obs) {
        obs = obs || {};
        var prefOff = (obs.prefValue === 0);
        if (obs.errorText) {
            return { ok: false, reason: "exception", prefOff: prefOff,
                detail: obs.errorText };
        }
        if (!obs.folderOk) {
            return { ok: false,
                reason: prefOff ? "pref_off" : "folder_create_failed",
                prefOff: prefOff,
                detail: "保存先フォルダを作成できませんでした" };
        }
        if (!obs.openOk) {
            return { ok: false,
                reason: prefOff ? "pref_off" : "open_failed",
                prefOff: prefOff,
                detail: "テストファイルを開けませんでした" };
        }
        if (!obs.writeOk) {
            return { ok: false,
                reason: prefOff ? "pref_off" : "write_failed",
                prefOff: prefOff,
                detail: "テストファイルへ書き込めませんでした" };
        }
        if (!obs.readBackOk) {
            return { ok: false, reason: "verify_failed",
                prefOff: prefOff,
                detail: "書き込んだ内容を読み戻せませんでした" };
        }
        return { ok: true, reason: "ok", prefOff: false, detail: "" };
    }

    // 実際に小さなテストファイルを書いて読み戻すことで、
    // スクリプトからのファイル書き込みが許可されているかを検査する。
    function probeWriteAccess() {
        var obs = { folderOk: false, openOk: false, writeOk: false,
            readBackOk: false, prefValue: scriptingWritePrefValue(),
            errorText: "" };
        var probeFile = null;
        try {
            var root = dataRootFolder();
            if (!root.exists) { root.create(); }
            obs.folderOk = !!root.exists;
            if (obs.folderOk) {
                probeFile = new File(root.fsName + "/write_probe.tmp");
                probeFile.encoding = "UTF-8";
                obs.openOk = !!probeFile.open("w");
                if (obs.openOk) {
                    var wrote = probeFile.write(
                        "cgpl-write-probe " + nowIso());
                    probeFile.close();
                    obs.writeOk = (wrote !== false) && !probeFile.error;
                    if (obs.writeOk) {
                        var back = readTextFile(probeFile);
                        obs.readBackOk = !!(back &&
                            back.indexOf("cgpl-write-probe") === 0);
                    }
                }
            }
        } catch (e) {
            obs.errorText = e.toString();
        }
        if (probeFile) {
            try {
                if (probeFile.exists) { probeFile.remove(); }
            } catch (e2) { /* 後片付けの失敗は検査結果に影響させない */ }
        }
        var result = evaluateWriteProbe(obs);
        result.seq = ++StorageHealth._seq;
        StorageHealth.probe = result;
        return result;
    }

    function buildScriptWriteSettingSteps() {
        return [
            "直し方:",
            "1. メニュー「編集（Edit）」＞「環境設定（Preferences）」" +
                "＞「スクリプトとエクスプレッション" +
                "（Scripting & Expressions）」を開く" +
                "（Macは「After Effects」メニュー＞「設定（Settings）」から）",
            "2. 「スクリプトによるファイルへの書き込みと" +
                "ネットワークへのアクセスを許可（Allow Scripts to " +
                "Write Files and Access Network）」にチェックを入れる",
            "3. 「OK」を押して閉じ、この下の「もう一度検査する」を押す"
        ];
    }

    function isPrefLikelyReason(reason, prefOff) {
        return !!prefOff || reason === "pref_off" ||
            reason === "open_failed" || reason === "write_failed" ||
            reason === "folder_create_failed";
    }

    function buildWritePermissionText(probe) {
        if (!probe || probe.ok) { return ""; }
        var lines = [];
        lines.push("⚠ 進捗を保存できない状態です");
        lines.push("学習は続けられますが、Clearの記録や進捗が" +
            "このPCに保存されません。先に次の設定を直すのがおすすめです。");
        if (isPrefLikelyReason(probe.reason, probe.prefOff)) {
            lines = lines.concat(buildScriptWriteSettingSteps());
        } else {
            lines.push("対処: 保存先フォルダ" +
                "（Documents/CG_Practical_Lab）の権限と、" +
                "ディスクの空き容量を確認してください。");
        }
        if (probe.detail) {
            lines.push("（検査結果: " + probe.detail + "）");
        }
        return lines.join("\n");
    }

    function buildSaveFailureText(saveResult, probe) {
        if (!saveResult || saveResult.ok) { return ""; }
        var lines = [];
        lines.push("⚠ 進捗を保存できませんでした");
        var prefOff = !!(probe && probe.prefOff);
        if (isPrefLikelyReason(saveResult.reason, prefOff)) {
            lines.push("原因の可能性: 「スクリプトによるファイルへの" +
                "書き込みとネットワークへのアクセスを許可」設定が" +
                "オフのままです。");
            lines = lines.concat(buildScriptWriteSettingSteps());
            lines.push("設定を直したら「もう一度検査する」を" +
                "押してください。いまの進捗はその時点で保存されます。");
        } else {
            lines.push("対処: 保存先フォルダ" +
                "（Documents/CG_Practical_Lab）の権限と空き容量を" +
                "確認し、「もう一度検査する」を押してください。");
        }
        if (saveResult.detail) {
            lines.push("（詳細: " + saveResult.detail + "）");
        }
        return lines.join("\n");
    }

    // パネル上部の警告文。優先順位: 保存失敗 > 書き込み検査失敗 >
    // バックアップ復旧の通知 > 復旧不能の通知。
    function buildStorageWarningText(health) {
        health = health || {};
        if (health.lastSave && !health.lastSave.ok) {
            return buildSaveFailureText(health.lastSave, health.probe);
        }
        // 保存成功が検査失敗より新しい場合だけ「書き込み可能」とみなす
        // （古い保存成功で、直近の検査失敗を隠さないため）
        var probeSeq = (health.probe &&
            typeof health.probe.seq === "number") ? health.probe.seq : 0;
        var saveSeq = (health.lastSave &&
            typeof health.lastSave.seq === "number") ?
            health.lastSave.seq : 0;
        var writeProven = !!(health.lastSave && health.lastSave.ok &&
            saveSeq >= probeSeq);
        if (!writeProven && health.probe && !health.probe.ok) {
            return buildWritePermissionText(health.probe);
        }
        if (health.recoveredFromBackup) {
            return "進捗ファイルが壊れていたため、直前の" +
                "バックアップから自動で復旧しました。記録は復旧時点の" +
                "ものに戻っています。そのまま学習を続けられます。";
        }
        if (health.loadCorruptNoBackup) {
            return "進捗ファイルが壊れていて、バックアップからも" +
                "復旧できませんでした。進捗は初期状態から始まります" +
                "（学習自体はそのまま続けられます）。";
        }
        return "";
    }

    // ------------------------------------------------------------------
    // カリキュラム読み込み
    // ------------------------------------------------------------------
    var Catalog = null;          // catalog.json の内容
    var LessonCache = {};        // lesson_id -> lesson データ

    function loadCatalog() {
        var folder = lessonsFolder();
        if (!folder) { return null; }
        var text = readTextFile(new File(folder.fsName + "/catalog.json"));
        if (!text) { return null; }
        try {
            return CPL_JSON.parse(text);
        } catch (e) {
            return null;
        }
    }

    function loadLesson(lessonId) {
        if (LessonCache[lessonId]) { return LessonCache[lessonId]; }
        var folder = lessonsFolder();
        if (!folder) { return null; }
        var text = readTextFile(
            new File(folder.fsName + "/" + lessonId + ".json"));
        if (!text) { return null; }
        try {
            var data = CPL_JSON.parse(text);
            LessonCache[lessonId] = data;
            return data;
        } catch (e) {
            return null;
        }
    }

    function findModule(lessonId, moduleId) {
        var lesson = loadLesson(lessonId);
        if (!lesson) { return null; }
        for (var i = 0; i < lesson.modules.length; i++) {
            if (lesson.modules[i].id === moduleId) {
                return lesson.modules[i];
            }
        }
        return null;
    }

    // ------------------------------------------------------------------
    // 進捗の保存・読み込み
    // 形式は Blender 編 / Unity 編と共通のネスト形式:
    //   {schema_version, course_id, ae_version, updated_at,
    //    lessons: {lessonId: {status, modules: {moduleId:
    //      {status, attempts, cleared_at, last_attempt_at, manual}}}}}
    // status は NOT_STARTED / IN_PROGRESS / CLEARED
    //
    // 後方互換: 旧形式（{version, updated_at, modules: {moduleId: ...}}
    // というフラット形式）の progress.json が残っている場合は、
    // 読み込み時にネスト形式へ移行し、その場で保存し直す。
    // ------------------------------------------------------------------
    var PROGRESS_SCHEMA_VERSION = 1;
    var COURSE_ID = "cg_practical_lab";

    function emptyProgress() {
        return {
            schema_version: PROGRESS_SCHEMA_VERSION,
            course_id: COURSE_ID,
            ae_version: (typeof app !== "undefined" && app.version) ?
                String(app.version) : null,
            updated_at: null,
            lessons: {}
        };
    }

    var Progress = emptyProgress();

    // "AE-00-01" / "AE-00-SUMMARY" -> "AE-00"
    function lessonIdOfModule(moduleId) {
        var parts = String(moduleId).split("-");
        return parts.length >= 2 ? parts[0] + "-" + parts[1] : moduleId;
    }

    function lessonEntry(lessonId) {
        if (!Progress.lessons) { Progress.lessons = {}; }
        if (!Progress.lessons[lessonId]) {
            Progress.lessons[lessonId] = {
                status: "NOT_STARTED", modules: {}
            };
        }
        return Progress.lessons[lessonId];
    }

    function moduleEntry(lessonId, moduleId) {
        var lesson = lessonEntry(lessonId);
        if (!lesson.modules) { lesson.modules = {}; }
        if (!lesson.modules[moduleId]) {
            lesson.modules[moduleId] = {
                status: "NOT_STARTED", attempts: 0,
                cleared_at: null, last_attempt_at: null, manual: false
            };
        }
        return lesson.modules[moduleId];
    }

    function moduleStatus(lessonId, moduleId) {
        var lessons = Progress.lessons || {};
        var lesson = lessons[lessonId];
        var entry = (lesson && lesson.modules) ?
            lesson.modules[moduleId] : null;
        return entry ? entry.status : "NOT_STARTED";
    }

    // Lesson 側の状態を Module の記録に追随させる
    // （Blender 編 core/progress.py / Unity 編 ProgressStore と同じ規則:
    //   全 Module が記録済みで全て CLEARED なら Lesson も CLEARED、
    //   1つでも着手済みなら IN_PROGRESS。CLEARED は安易に格下げしない）
    function refreshLessonStatus(lessonId) {
        var lesson = lessonEntry(lessonId);
        var modules = lesson.modules || {};
        var recordedIds = [];
        for (var k in modules) {
            if (modules.hasOwnProperty(k)) { recordedIds.push(k); }
        }
        if (recordedIds.length === 0) { return; }
        var anyStarted = false;
        for (var i = 0; i < recordedIds.length; i++) {
            if (modules[recordedIds[i]].status !== "NOT_STARTED") {
                anyStarted = true;
                break;
            }
        }
        var lessonData = loadLesson(lessonId);
        var allCleared = false;
        if (lessonData && lessonData.modules &&
                lessonData.modules.length > 0) {
            allCleared = true;
            for (var j = 0; j < lessonData.modules.length; j++) {
                var mid = lessonData.modules[j].id;
                if (!modules[mid] || modules[mid].status !== "CLEARED") {
                    allCleared = false;
                    break;
                }
            }
        }
        if (allCleared) {
            lesson.status = "CLEARED";
        } else if (anyStarted && lesson.status !== "CLEARED") {
            lesson.status = "IN_PROGRESS";
        }
    }

    // 旧フラット形式 {modules: {moduleId: entry}} をネスト形式へ変換する
    function migrateFlatProgress(data) {
        var migrated = emptyProgress();
        migrated.updated_at = data.updated_at || null;
        var flat = data.modules || {};
        for (var moduleId in flat) {
            if (!flat.hasOwnProperty(moduleId)) { continue; }
            var src = flat[moduleId] || {};
            var lessonId = lessonIdOfModule(moduleId);
            if (!migrated.lessons[lessonId]) {
                migrated.lessons[lessonId] = {
                    status: "NOT_STARTED", modules: {}
                };
            }
            migrated.lessons[lessonId].modules[moduleId] = {
                status: src.status || "NOT_STARTED",
                attempts: src.attempts || 0,
                cleared_at: (src.cleared_at !== undefined) ?
                    src.cleared_at : null,
                last_attempt_at: (src.last_attempt_at !== undefined) ?
                    src.last_attempt_at : null,
                manual: !!src.manual
            };
        }
        var saved = Progress;
        Progress = migrated;
        for (var lid in migrated.lessons) {
            if (migrated.lessons.hasOwnProperty(lid)) {
                refreshLessonStatus(lid);
            }
        }
        Progress = saved;
        return migrated;
    }

    // 進捗テキストの解析（純粋関数）。
    // 戻り値: {ok, kind: "nested"/"flat"/"missing"/"invalid", data, error}
    // schema_version の無い旧ネスト形式・旧フラット形式も読める。
    function parseProgressText(text) {
        if (text === null || text === undefined || text === "") {
            return { ok: false, kind: "missing", data: null, error: "" };
        }
        var data = null;
        try {
            data = CPL_JSON.parse(text);
        } catch (e) {
            return { ok: false, kind: "invalid", data: null,
                error: e.toString() };
        }
        if (data && data.lessons) {
            return { ok: true, kind: "nested", data: data, error: "" };
        }
        if (data && data.modules) {
            return { ok: true, kind: "flat", data: data, error: "" };
        }
        return { ok: false, kind: "invalid", data: null,
            error: "進捗データの形式が想定と違います" };
    }

    // 読み込んだ進捗データを現行形式へ整える。
    // schema_version / course_id が無ければ補い、旧フラット形式は
    // ネスト形式へ移行する（記録内容は保持する）。
    function normalizeProgressData(data) {
        if (!data) { return emptyProgress(); }
        if (data.lessons) {
            return {
                schema_version:
                    (typeof data.schema_version === "number") ?
                        data.schema_version : PROGRESS_SCHEMA_VERSION,
                course_id: data.course_id || COURSE_ID,
                ae_version: (data.ae_version !== undefined) ?
                    data.ae_version :
                    ((typeof app !== "undefined" && app.version) ?
                        String(app.version) : null),
                updated_at: data.updated_at || null,
                lessons: data.lessons || {}
            };
        }
        if (data.modules) { return migrateFlatProgress(data); }
        return emptyProgress();
    }

    // 保存前に現行ファイルを .bak へ回してよいか（純粋関数）。
    // 壊れた本体で正常なバックアップを上書きしないため、
    // 本体が正常に読めたときだけ回す。
    function shouldRotateBackup(mainParsed) {
        return !!(mainParsed && mainParsed.ok);
    }

    // 本体とバックアップのどちらから復旧するか（純粋関数）。
    function chooseProgressSource(mainParsed, bakParsed) {
        if (mainParsed && mainParsed.ok) {
            return { source: "main", recovered: false,
                data: mainParsed.data, kind: mainParsed.kind };
        }
        if (bakParsed && bakParsed.ok) {
            return { source: "backup", recovered: true,
                data: bakParsed.data, kind: bakParsed.kind };
        }
        return { source: "empty", recovered: false, data: null,
            kind: "missing" };
    }

    function loadProgress() {
        var mainText = readTextFile(progressFile());
        var mainParsed = parseProgressText(mainText);
        var bakParsed = { ok: false, kind: "missing", data: null,
            error: "" };
        if (!mainParsed.ok) {
            bakParsed = parseProgressText(
                readTextFile(progressBackupFile()));
        }
        var choice = chooseProgressSource(mainParsed, bakParsed);
        StorageHealth.recoveredFromBackup = false;
        StorageHealth.loadCorruptNoBackup = false;
        if (choice.source === "main") {
            Progress = normalizeProgressData(choice.data);
            if (choice.kind === "flat") {
                // 旧フラット形式 → ネスト形式へ移行し、保存し直す
                saveProgress();
            }
            return;
        }
        if (choice.source === "backup") {
            // 本体が壊れている（または無い）ため、直近世代
            // バックアップから自動復旧し、本体へ書き戻す。
            // 壊れた本体は .bak へ回さない（shouldRotateBackup）。
            Progress = normalizeProgressData(choice.data);
            StorageHealth.recoveredFromBackup = true;
            saveProgress();
            return;
        }
        Progress = emptyProgress();
        if (mainText && mainText.length > 0) {
            StorageHealth.loadCorruptNoBackup = true;
        }
    }

    // 保存の実処理: 本体が正常なら .bak へ回してから書き、
    // 書き込み後に読み戻して検証する。戻り値: {ok, reason, detail}
    function writeProgressWithBackup(text) {
        try {
            var root = dataRootFolder();
            if (!root.exists) { root.create(); }
            if (!root.exists) {
                return { ok: false, reason: "folder_create_failed",
                    detail: "保存先フォルダを作成できませんでした",
                    rotatedBackup: false };
            }
            var file = progressFile();
            var rotated = false;
            if (file.exists) {
                var currentText = readTextFile(file);
                var currentParsed = parseProgressText(currentText);
                if (shouldRotateBackup(currentParsed)) {
                    var bakResult = writeTextFileResult(
                        progressBackupFile(), currentText);
                    rotated = bakResult.ok;
                }
            }
            var writeResult = writeTextFileResult(file, text);
            if (!writeResult.ok) {
                return { ok: false, reason: writeResult.reason,
                    detail: writeResult.detail, rotatedBackup: rotated };
            }
            var verifyParsed = parseProgressText(readTextFile(file));
            if (!verifyParsed.ok) {
                return { ok: false, reason: "verify_failed",
                    detail: "保存後の読み戻しで進捗データを" +
                        "確認できませんでした",
                    rotatedBackup: rotated };
            }
            return { ok: true, reason: "ok", detail: "",
                rotatedBackup: rotated };
        } catch (e) {
            return { ok: false, reason: "exception",
                detail: e.toString(), rotatedBackup: false };
        }
    }

    // 進捗を保存する。失敗は握りつぶさず StorageHealth へ記録し、
    // パネルの警告表示（refreshStorageWarning）に反映する。
    function saveProgress() {
        if (typeof Progress.schema_version !== "number") {
            Progress.schema_version = PROGRESS_SCHEMA_VERSION;
        }
        if (!Progress.course_id) { Progress.course_id = COURSE_ID; }
        if (!Progress.lessons) { Progress.lessons = {}; }
        Progress.updated_at = nowIso();
        var result = writeProgressWithBackup(
            CPL_JSON.stringify(Progress, 2));
        result.seq = ++StorageHealth._seq;
        StorageHealth.lastSave = result;
        if (result.ok) {
            // 保存が通ったこと自体が書き込み可能の証明になる
            StorageHealth.probe = { ok: true, reason: "ok",
                prefOff: false, detail: "" };
        }
        refreshStorageWarning();
        return result;
    }

    function isUnlocked(moduleData) {
        var lessonId = moduleData.lesson_id ||
            lessonIdOfModule(moduleData.id);
        var prereqs = moduleData.prerequisites || [];
        for (var i = 0; i < prereqs.length; i++) {
            if (moduleStatus(lessonId, prereqs[i]) !== "CLEARED") {
                return false;
            }
        }
        return true;
    }

    function overallProgress() {
        var total = 0, cleared = 0;
        if (!Catalog) { return { total: 0, cleared: 0, ratio: 0 }; }
        for (var i = 0; i < Catalog.lessons.length; i++) {
            var lessonId = Catalog.lessons[i].id;
            var lesson = loadLesson(lessonId);
            if (!lesson) { continue; }
            for (var j = 0; j < lesson.modules.length; j++) {
                total++;
                if (moduleStatus(lessonId, lesson.modules[j].id) ===
                        "CLEARED") {
                    cleared++;
                }
            }
        }
        return {
            total: total, cleared: cleared,
            ratio: total > 0 ? cleared / total : 0
        };
    }

    // ------------------------------------------------------------------
    // Validator（判定エンジン）
    // 戻り値: {status, message, degraded_from}
    //   status: "PASS" / "FAIL" / "MANUAL_PENDING" / "NOT_IMPLEMENTED"
    // Blender 編 / Unity 編と同じセマンティクス:
    //   - MANUAL は本人確認待ち（MANUAL_PENDING）
    //   - VISUAL は合否を確定せず、チェックリスト付き本人確認へ縮退
    //   - 自動条件は app.project に対して忠実に評価できるものだけ
    // ------------------------------------------------------------------
    function resultPass(message) {
        return { status: "PASS", message: message, degraded_from: null };
    }
    function resultFail(message) {
        return { status: "FAIL", message: message, degraded_from: null };
    }
    function resultManual(message, checklist, degradedFrom) {
        return {
            status: "MANUAL_PENDING", message: message,
            checklist: checklist || [], degraded_from: degradedFrom || null
        };
    }
    function resultNotImplemented(message) {
        return {
            status: "NOT_IMPLEMENTED", message: message,
            degraded_from: null
        };
    }

    function activeComp() {
        if (typeof app === "undefined" || !app.project) { return null; }
        var item = app.project.activeItem;
        if (item && item instanceof CompItem) { return item; }
        return null;
    }

    function targetComp(cond) {
        if (cond.comp_name) {
            for (var i = 1; i <= app.project.numItems; i++) {
                var item = app.project.item(i);
                if (item instanceof CompItem && item.name === cond.comp_name) {
                    return item;
                }
            }
            return null;
        }
        return activeComp();
    }

    function countProjectItems(itemType) {
        var count = 0;
        for (var i = 1; i <= app.project.numItems; i++) {
            var item = app.project.item(i);
            if (!itemType) { count++; }
            else if (itemType === "comp" && item instanceof CompItem) { count++; }
            else if (itemType === "footage" && item instanceof FootageItem) { count++; }
            else if (itemType === "folder" && item instanceof FolderItem) { count++; }
        }
        return count;
    }

    function layerKindMatches(layer, kind) {
        if (!kind) { return true; }
        if (kind === "camera") { return layer instanceof CameraLayer; }
        if (kind === "light") { return layer instanceof LightLayer; }
        if (kind === "text") { return layer instanceof TextLayer; }
        if (kind === "shape") { return layer instanceof ShapeLayer; }
        if (kind === "comp") {
            return (layer instanceof AVLayer) &&
                (layer.source instanceof CompItem);
        }
        if (kind === "footage") {
            return (layer instanceof AVLayer) &&
                (layer.source instanceof FootageItem);
        }
        if (kind === "null") {
            // Null オブジェクトは source を持たない AVLayer として判定する
            return (layer instanceof AVLayer) &&
                !(layer instanceof CameraLayer) &&
                !(layer instanceof LightLayer) &&
                (layer.source === null || layer.source === undefined);
        }
        return false;
    }

    function layersOf(comp) {
        var layers = [];
        if (!comp) { return layers; }
        for (var i = 1; i <= comp.numLayers; i++) {
            layers.push(comp.layer(i));
        }
        return layers;
    }

    function countLayers(comp, cond) {
        var layers = layersOf(comp);
        var count = 0;
        for (var i = 0; i < layers.length; i++) {
            if (cond.layer_name && layers[i].name !== cond.layer_name) {
                continue;
            }
            if (!layerKindMatches(layers[i], cond.layer_kind)) { continue; }
            count++;
        }
        return count;
    }

    function countEffects(comp, cond) {
        var layers = layersOf(comp);
        var total = 0;
        for (var i = 0; i < layers.length; i++) {
            var layer = layers[i];
            if (cond.layer_name && layer.name !== cond.layer_name) { continue; }
            if (!layerKindMatches(layer, cond.layer_kind)) { continue; }
            var parade = null;
            try {
                parade = layer.property("ADBE Effect Parade");
            } catch (e) { parade = null; }
            if (!parade) { continue; }
            for (var j = 1; j <= parade.numProperties; j++) {
                var effect = parade.property(j);
                if (cond.effect_match_name &&
                    effect.matchName !== cond.effect_match_name) {
                    continue;
                }
                if (cond.effect_name_contains &&
                    effect.name.indexOf(cond.effect_name_contains) < 0) {
                    continue;
                }
                total++;
            }
        }
        return total;
    }

    // プロパティツリーを走査し、Keyframe 数の最大値を返す（早期終了あり）
    function scanMaxKeys(prop, depth, limit, state) {
        if (state.max >= limit || depth > 8) { return; }
        var numProps = 0;
        try {
            if (prop.propertyType === PropertyType.PROPERTY) {
                if (prop.numKeys && prop.numKeys > state.max) {
                    state.max = prop.numKeys;
                }
                return;
            }
            numProps = prop.numProperties || 0;
        } catch (e) {
            return;
        }
        for (var i = 1; i <= numProps; i++) {
            if (state.max >= limit) { return; }
            var child = null;
            try { child = prop.property(i); } catch (e2) { child = null; }
            if (child) { scanMaxKeys(child, depth + 1, limit, state); }
        }
    }

    function maxKeyframesInComp(comp) {
        var state = { max: 0 };
        var layers = layersOf(comp);
        for (var i = 0; i < layers.length; i++) {
            scanMaxKeys(layers[i], 0, 9999, state);
        }
        return state.max;
    }

    function hasShapeGroup(comp) {
        var layers = layersOf(comp);
        for (var i = 0; i < layers.length; i++) {
            if (!(layers[i] instanceof ShapeLayer)) { continue; }
            var root = null;
            try {
                root = layers[i].property("ADBE Root Vectors Group");
            } catch (e) { root = null; }
            if (!root) { continue; }
            for (var j = 1; j <= root.numProperties; j++) {
                var child = root.property(j);
                if (child.matchName === "ADBE Vector Group") { return true; }
            }
        }
        return false;
    }

    function evaluateCondition(cond) {
        var type = cond.type;
        var desc = cond.description || "";

        if (type === "MANUAL") {
            return resultManual(desc, cond.checklist || null, null);
        }
        if (type === "VISUAL") {
            // VISUAL は見た目の確認であり、スクリプトでは合否を確定
            // できない。チェックリスト付き本人確認へ縮退する。
            var list = cond.checklist || [desc];
            return resultManual(desc, list, "VISUAL");
        }
        if (typeof app === "undefined" || !app.project) {
            return resultFail("After Effects のプロジェクトが開かれていません");
        }

        var check = cond.check || "";
        var op = cond.operator || "==";
        var expected = cond.value;

        try {
            if (check === "project_saved") {
                var saved = !!(app.project.file !== null &&
                    app.project.file !== undefined);
                return compareValues(saved ? 1 : 0, op, expected ? 1 : 0) ||
                    saved === expected
                    ? resultPass(desc)
                    : resultFail(desc + "（未保存です）");
            }
            if (check === "project_items_count") {
                var nItems = countProjectItems(cond.item_type || null);
                return compareValues(nItems, op, expected)
                    ? resultPass(desc + "（現在 " + nItems + " 件）")
                    : resultFail(desc + "（現在 " + nItems + " 件）");
            }
            if (check === "comps_count") {
                var nComps = countProjectItems("comp");
                return compareValues(nComps, op, expected)
                    ? resultPass(desc + "（現在 " + nComps + " 件）")
                    : resultFail(desc + "（現在 " + nComps + " 件）");
            }
            if (check === "active_comp_exists") {
                var has = activeComp() ? 1 : 0;
                return compareValues(has, op, expected)
                    ? resultPass(desc)
                    : resultFail(desc + "（Compositionがアクティブではありません）");
            }
            if (check === "comp_exists") {
                var comp = targetComp(cond);
                var compCount = 0;
                if (cond.comp_name) {
                    compCount = comp ? 1 : 0;
                } else {
                    compCount = countProjectItems("comp");
                }
                return compareValues(compCount, op,
                        expected === undefined ? 1 : expected)
                    ? resultPass(desc)
                    : resultFail(desc + "（対象のCompositionがありません）");
            }
            if (check === "layer_exists" || check === "layer_kind_exists") {
                var tComp = targetComp(cond);
                if (!tComp) {
                    return resultFail(desc +
                        "（対象のCompositionが開かれていません）");
                }
                var nLayers = countLayers(tComp, cond);
                return compareValues(nLayers, op,
                        expected === undefined ? 1 : expected)
                    ? resultPass(desc + "（現在 " + nLayers + " 件）")
                    : resultFail(desc + "（現在 " + nLayers + " 件）");
            }
            if (check === "effect_exists") {
                var eComp = targetComp(cond);
                if (!eComp) {
                    return resultFail(desc +
                        "（対象のCompositionが開かれていません）");
                }
                var nEffects = countEffects(eComp, cond);
                return compareValues(nEffects, op,
                        expected === undefined ? 1 : expected)
                    ? resultPass(desc + "（現在 " + nEffects + " 件）")
                    : resultFail(desc + "（現在 " + nEffects + " 件）");
            }
            if (check === "keyframe_exists") {
                var kComp = targetComp(cond);
                if (!kComp) {
                    return resultFail(desc +
                        "（対象のCompositionが開かれていません）");
                }
                var minKeys = cond.min_keys || expected || 2;
                var found = maxKeyframesInComp(kComp);
                return found >= minKeys
                    ? resultPass(desc + "（最大 " + found + " キー）")
                    : resultFail(desc + "（最大 " + found + " キー）");
            }
            if (check === "shape_group_exists") {
                var sComp = targetComp(cond);
                if (!sComp) {
                    return resultFail(desc +
                        "（対象のCompositionが開かれていません）");
                }
                return hasShapeGroup(sComp)
                    ? resultPass(desc)
                    : resultFail(desc + "（Groupが見つかりません）");
            }
            if (check === "comp_property") {
                var pComp = targetComp(cond);
                if (!pComp) {
                    return resultFail(desc +
                        "（対象のCompositionが開かれていません）");
                }
                var compValue = pComp[cond.property];
                return compareValues(compValue, op, expected)
                    ? resultPass(desc + "（現在 " + compValue + "）")
                    : resultFail(desc + "（現在 " + compValue + "）");
            }
            if (check === "layer_property_exists") {
                var lComp = targetComp(cond);
                if (!lComp) {
                    return resultFail(desc +
                        "（対象のCompositionが開かれていません）");
                }
                var layers = layersOf(lComp);
                var matched = 0;
                for (var li = 0; li < layers.length; li++) {
                    var lv = null;
                    try { lv = layers[li][cond.property]; }
                    catch (e3) { lv = null; }
                    if (lv !== null && lv !== undefined &&
                        compareValues(lv, op, expected)) {
                        matched++;
                    }
                }
                return matched >= 1
                    ? resultPass(desc)
                    : resultFail(desc + "（条件を満たすLayerがありません）");
            }
            if (check === "layer_property") {
                var vComp = targetComp(cond);
                if (!vComp) {
                    return resultFail(desc +
                        "（対象のCompositionが開かれていません）");
                }
                var vLayers = layersOf(vComp);
                for (var vi = 0; vi < vLayers.length; vi++) {
                    var layer = vLayers[vi];
                    if (cond.layer_name && layer.name !== cond.layer_name) {
                        continue;
                    }
                    if (!layerKindMatches(layer, cond.layer_kind)) {
                        continue;
                    }
                    var prop = null;
                    try {
                        prop = cond.match_name
                            ? layer.property(cond.match_name)
                            : layer.property(cond.property);
                    } catch (e4) { prop = null; }
                    if (!prop || !prop.valueAtTime) { continue; }
                    var value = prop.valueAtTime(vComp.time, false);
                    if (value instanceof Array) {
                        var allOk = value.length === expected.length;
                        for (var ai = 0; ai < value.length && allOk; ai++) {
                            if (!compareValues(value[ai], op,
                                    expected[ai])) {
                                allOk = false;
                            }
                        }
                        if (allOk) { return resultPass(desc); }
                    } else if (compareValues(value, op, expected)) {
                        return resultPass(desc);
                    }
                }
                return resultFail(desc + "（条件を満たす値がありません）");
            }
        } catch (e) {
            return resultFail(desc + "（判定中にエラー: " + e.toString() + "）");
        }

        return resultNotImplemented(
            desc + "（この条件は AE パネルでは未実装のため本人確認が必要です）");
    }

    function evaluateModule(moduleData) {
        var results = [];
        var conditions = moduleData.clear_conditions || [];
        for (var i = 0; i < conditions.length; i++) {
            results.push(evaluateCondition(conditions[i]));
        }
        return results;
    }

    function summarizeResults(results) {
        var hasFail = false, hasManual = false, hasNotImpl = false;
        for (var i = 0; i < results.length; i++) {
            if (results[i].status === "FAIL") { hasFail = true; }
            else if (results[i].status === "MANUAL_PENDING") { hasManual = true; }
            else if (results[i].status === "NOT_IMPLEMENTED") { hasNotImpl = true; }
        }
        if (hasFail) { return "FAIL"; }
        if (hasManual || hasNotImpl) { return "MANUAL_PENDING"; }
        return "PASS";
    }

    // ------------------------------------------------------------------
    // 練習環境（Project パネル内の専用フォルダに隔離する）
    // リセットは PL_Practice フォルダ内のアイテムだけを削除し、
    // ユーザーの素材・Composition には一切触れない。
    // ------------------------------------------------------------------
    function findPracticeFolder() {
        if (typeof app === "undefined" || !app.project) { return null; }
        for (var i = 1; i <= app.project.numItems; i++) {
            var item = app.project.item(i);
            if (item instanceof FolderItem &&
                item.name === PRACTICE_FOLDER_NAME &&
                item.parentFolder === app.project.rootFolder) {
                return item;
            }
        }
        return null;
    }

    function ensurePracticeFolder() {
        var folder = findPracticeFolder();
        if (folder) { return folder; }
        return app.project.items.addFolder(PRACTICE_FOLDER_NAME);
    }

    function practiceCompName(lessonId) {
        return "PL_" + lessonId;
    }

    function createPracticeComp(lessonId) {
        var folder = ensurePracticeFolder();
        var name = practiceCompName(lessonId);
        for (var i = 1; i <= app.project.numItems; i++) {
            var item = app.project.item(i);
            if (item instanceof CompItem && item.name === name) {
                item.openInViewer();
                return item;
            }
        }
        var comp = app.project.items.addComp(name, 1920, 1080, 1.0, 10.0, 30);
        comp.parentFolder = folder;
        comp.openInViewer();
        return comp;
    }

    function isInPractice(item, folder) {
        var parent = item.parentFolder;
        while (parent) {
            if (parent === folder) { return true; }
            if (parent === app.project.rootFolder) { return false; }
            parent = parent.parentFolder;
        }
        return false;
    }

    // Module単位の初期化対象か（純粋関数）。
    // PL_Practice フォルダ内の、対象Lessonの練習コンポだけを対象にする。
    // info: {name, isComp, inPractice}
    function isPracticeCompTarget(info, lessonId) {
        return !!(info && info.isComp && info.inPractice &&
            info.name === practiceCompName(lessonId));
    }

    function collectPracticeCompTargets(lessonId) {
        var targets = [];
        if (typeof app === "undefined" || !app.project) { return targets; }
        var folder = findPracticeFolder();
        if (!folder) { return targets; }
        for (var i = 1; i <= app.project.numItems; i++) {
            var item = app.project.item(i);
            var info = {
                name: item.name,
                isComp: item instanceof CompItem,
                inPractice: isInPractice(item, folder)
            };
            if (isPracticeCompTarget(info, lessonId)) {
                targets.push(item);
            }
        }
        return targets;
    }

    // 現在のModule（Lesson）の練習コンポを削除して作り直す。
    // PL_Practice フォルダ外の同名コンポには触れない。進捗は消さない。
    function rebuildPracticeComp(lessonId) {
        var name = practiceCompName(lessonId);
        if (typeof app === "undefined" || !app.project) {
            return { ok: false, removed: 0, name: name,
                message: "After Effects のプロジェクトが" +
                    "開かれていません" };
        }
        var targets = collectPracticeCompTargets(lessonId);
        var removed = 0;
        var undoStarted = false;
        try {
            if (app.beginUndoGroup) {
                app.beginUndoGroup(
                    "CG PRACTICAL LAB: 練習コンポを初期状態に戻す");
                undoStarted = true;
            }
            for (var i = targets.length - 1; i >= 0; i--) {
                targets[i].remove();
                removed++;
            }
            var folder = ensurePracticeFolder();
            var comp = app.project.items.addComp(
                name, 1920, 1080, 1.0, 10.0, 30);
            comp.parentFolder = folder;
            comp.openInViewer();
            if (undoStarted && app.endUndoGroup) { app.endUndoGroup(); }
            return { ok: true, removed: removed, name: name,
                message: "練習コンポ「" + name +
                    "」を初期状態で作り直しました" };
        } catch (e) {
            if (undoStarted) {
                try { app.endUndoGroup(); } catch (e2) { /* 無視 */ }
            }
            return { ok: false, removed: removed, name: name,
                message: "練習コンポを作り直せませんでした（" +
                    e.toString() + "）" };
        }
    }

    // 練習コンポの作り直しに合わせて、手順ガイドだけを最初に戻す。
    // 進捗（Clear・試行回数）は一切変更しない。
    function resetModulePracticeState() {
        Session.stepIndex = 0;
        Session.completedSteps = {};
        Session.lastResults = null;
        Session.lastSummary = null;
        Session.stepNotice = "練習コンポを初期状態に戻しました。" +
            "手順1からやり直せます（進捗の記録はそのままです）。";
        captureStepBaseline();
    }

    function resetPractice() {
        var folder = findPracticeFolder();
        if (!folder) { return 0; }
        var targets = [];
        for (var i = 1; i <= app.project.numItems; i++) {
            var item = app.project.item(i);
            if (item !== folder && isInPractice(item, folder)) {
                targets.push(item);
            }
        }
        for (var j = targets.length - 1; j >= 0; j--) {
            targets[j].remove();
        }
        return targets.length;
    }

    // ------------------------------------------------------------------
    // Module の実施フロー
    // ------------------------------------------------------------------
    var Session = {
        lessonId: null,
        moduleId: null,
        stepIndex: 0,
        completedSteps: {},
        stepBaselineDetected: false,
        stepNotice: "",
        startDismissed: false,
        lastResults: null,
        lastSummary: null
    };

    // 進捗が1件でも記録されているか（初回スタート画面の判定用）
    function hasAnyProgress() {
        var lessons = Progress.lessons || {};
        for (var lessonId in lessons) {
            if (!lessons.hasOwnProperty(lessonId)) { continue; }
            var modules = (lessons[lessonId] && lessons[lessonId].modules) || {};
            for (var moduleId in modules) {
                if (!modules.hasOwnProperty(moduleId)) { continue; }
                var entry = modules[moduleId] || {};
                if (entry.status && entry.status !== "NOT_STARTED") {
                    return true;
                }
                if (entry.attempts && entry.attempts > 0) { return true; }
            }
        }
        return false;
    }

    // Module が開始済みか（「始める」ボタン押下後）。
    // 選択しただけでは開始しない（開いたら急に始まっている状態にしない）。
    function isStarted(moduleData) {
        if (!moduleData) { return false; }
        var lessonId = moduleData.lesson_id ||
            lessonIdOfModule(moduleData.id);
        return moduleStatus(lessonId, moduleData.id) !== "NOT_STARTED";
    }

    // 現在手順になった時点の検知状態を基準として記録する。
    // 基準時点で既に検知できている手順は自動では進めず、
    // 学習者の「次の手順へ」操作で進める（最初から満たされている
    // 手順で手応えなく進んでしまわないため）。
    function captureStepBaseline() {
        var moduleData = currentModuleData();
        if (!moduleData || !isStarted(moduleData)) {
            Session.stepBaselineDetected = false;
            return;
        }
        var steps = moduleData.steps || [];
        if (steps.length === 0 || Session.stepIndex >= steps.length) {
            Session.stepBaselineDetected = false;
            return;
        }
        var detection = detectStep(steps[Session.stepIndex], Session.lessonId);
        Session.stepBaselineDetected = detection.detected === true;
    }

    function resetStepState() {
        Session.stepIndex = 0;
        Session.completedSteps = {};
        Session.stepNotice = "";
        Session.lastResults = null;
        Session.lastSummary = null;
        var moduleData = currentModuleData();
        if (moduleData && moduleStatus(Session.lessonId, moduleData.id) ===
                "CLEARED") {
            // Clear済み Module の再表示では全手順を完了として示す
            var steps = moduleData.steps || [];
            for (var i = 0; i < steps.length; i++) {
                Session.completedSteps[i] = true;
            }
            Session.stepIndex = steps.length > 0 ? steps.length - 1 : 0;
        }
        captureStepBaseline();
    }

    function activateStep(index) {
        var moduleData = currentModuleData();
        var steps = moduleData ? (moduleData.steps || []) : [];
        if (steps.length === 0) {
            Session.stepIndex = 0;
            Session.stepBaselineDetected = false;
            return;
        }
        if (index < 0) { index = 0; }
        if (index >= steps.length) { index = steps.length - 1; }
        Session.stepIndex = index;
        captureStepBaseline();
    }

    function markAllStepsCompleted() {
        var moduleData = currentModuleData();
        if (!moduleData) { return; }
        var steps = moduleData.steps || [];
        for (var i = 0; i < steps.length; i++) {
            Session.completedSteps[i] = true;
        }
    }

    // Module を開始する（進行中にし、手順ガイドを初期化する）
    function startCurrentModule() {
        var moduleData = currentModuleData();
        if (!moduleData) { return; }
        var entry = moduleEntry(Session.lessonId, moduleData.id);
        if (entry.status === "NOT_STARTED") {
            entry.status = "IN_PROGRESS";
            refreshLessonStatus(Session.lessonId);
            saveProgress();
        }
        resetStepState();
        Session.stepNotice =
            "Moduleを開始しました。まず「いまやること」の手順を行ってください。";
        refreshAll();
    }

    function checkCurrentModule() {
        var moduleData = findModule(Session.lessonId, Session.moduleId);
        if (!moduleData) { return null; }
        var entry = moduleEntry(Session.lessonId, Session.moduleId);
        entry.attempts += 1;
        entry.last_attempt_at = nowIso();
        if (entry.status === "NOT_STARTED") {
            entry.status = "IN_PROGRESS";
        }
        var results = evaluateModule(moduleData);
        var summary = summarizeResults(results);
        Session.lastResults = results;
        Session.lastSummary = summary;
        if (summary === "PASS") {
            entry.status = "CLEARED";
            entry.manual = false;
            entry.cleared_at = nowIso();
            markAllStepsCompleted();
            Session.stepNotice = "";
        }
        refreshLessonStatus(Session.lessonId);
        saveProgress();
        return { results: results, summary: summary };
    }

    function manualCompleteCurrentModule() {
        var moduleData = findModule(Session.lessonId, Session.moduleId);
        if (!moduleData) { return { ok: false, reason: "no_module" }; }
        if (!moduleData.allow_manual_completion) {
            return { ok: false, reason: "not_allowed" };
        }
        // 自動条件が FAIL のまま手動完了はさせない
        var results = evaluateModule(moduleData);
        Session.lastResults = results;
        Session.lastSummary = summarizeResults(results);
        for (var i = 0; i < results.length; i++) {
            if (results[i].status === "FAIL") {
                saveProgress();
                return { ok: false, reason: "auto_fail", results: results };
            }
        }
        var entry = moduleEntry(Session.lessonId, Session.moduleId);
        entry.attempts += 1;
        entry.last_attempt_at = nowIso();
        entry.status = "CLEARED";
        entry.manual = true;
        entry.cleared_at = nowIso();
        markAllStepsCompleted();
        Session.stepNotice = "";
        refreshLessonStatus(Session.lessonId);
        saveProgress();
        return { ok: true, results: results };
    }

    function retryCurrentModule() {
        var entry = moduleEntry(Session.lessonId, Session.moduleId);
        // やり直しは「開始済みのまま最初から」に戻す（未開始には戻さない）
        entry.status = "IN_PROGRESS";
        entry.manual = false;
        entry.cleared_at = null;
        resetStepState();
        Session.stepNotice = "最初からやり直します。手順1から進めてください。";
        refreshLessonStatus(Session.lessonId);
        saveProgress();
    }

// ------------------------------------------------------------------
// UI（ScriptUI ドッキング可能パネル）
// ガイド再設計（デモプレイ第2回フィードバック対応、3ホスト共通）:
//   用語: 「いまやること」「達成条件」「確認する」「次の手順へ」「次のModuleへ」
//   構成: 「いまやること」カード最上部（現在の手順1件＋見分け方＋
//     自動チェック＋大きな「確認する」＋結果＋次へボタン）→
//     達成条件チェックリスト常時表示 → Lesson/Module選択 →
//     目標・解説・全手順・注意事項は折りたたみ（トグルボタン）→ 練習環境
//   初回（進捗なし）はスタート画面を出し、Module は
//     「このModuleを始める」ボタンで開始する。
//   手順の自動検知はタイマー監視をせず、パネル操作のたびに
//     現在状態を評価する（detectStep 参照）。
// ------------------------------------------------------------------
var UI = {};

function statusMark(moduleData) {
var status = moduleStatus(
moduleData.lesson_id || lessonIdOfModule(moduleData.id),
moduleData.id);
if (status === "CLEARED") { return "[済]";}
if (!isUnlocked(moduleData)) { return "[鍵]";}
if (status === "IN_PROGRESS") { return "[進]";}
return "[　]";
}

function currentLessonData() {
return Session.lessonId? loadLesson(Session.lessonId): null;
}

function currentModuleData() {
if (!Session.lessonId ||!Session.moduleId) { return null;}
return findModule(Session.lessonId, Session.moduleId);
}

// 保存まわりの警告表示（書き込み許可・保存失敗・復旧通知）。
// 警告が無いときは領域ごと隠す。
function refreshStorageWarning() {
if (!UI.storageText) { return;}
var text = buildStorageWarningText(StorageHealth);
UI.storageText.text = text;
UI.storageGroup.visible = text.length > 0;
var actionable = !!((StorageHealth.probe && !StorageHealth.probe.ok) ||
(StorageHealth.lastSave && !StorageHealth.lastSave.ok));
UI.storageBtnRow.visible = actionable;
relayoutPanel();
}

// 環境設定の「スクリプトとエクスプレッション」を開く
// （コマンドID 3131。開けなければ手順文の表示に落とす）
function openScriptingPreferences() {
try {
if (typeof app !== "undefined" && app.executeCommand) {
app.executeCommand(3131);
return;
}
} catch (e) { /* 下の案内表示に落とす */ }
if (UI.resultText) {
UI.resultText.text =
"環境設定を開けませんでした。メニュー「編集（Edit）」＞" +
"「環境設定（Preferences）」＞「スクリプトとエクスプレッション" +
"（Scripting & Expressions）」から開いてください。";
}
}

// 書き込み検査をやり直す。直っていたら、その場で現在の進捗を
// 保存し、保存できなかった間の記録も残す。
function recheckStorage() {
var probe = probeWriteAccess();
if (probe.ok) {
var saved = saveProgress();
refreshAll();
if (UI.resultText) {
UI.resultText.text = saved.ok
? "保存できるようになりました。現在の進捗を保存しました。"
: "書き込み検査は通りましたが、進捗の保存に失敗しました。" +
"上の警告を確認してください。";
}
} else {
refreshAll();
if (UI.resultText) {
UI.resultText.text =
"まだ保存できない状態です。上の手順で設定を確認してください。";
}
}
}

function refreshHeader() {
if (!UI.progressText) { return;}
var p = overallProgress();
UI.progressText.text = "全体進捗: " + p.cleared + " / " + p.total +
" Module (" + Math.round(p.ratio * 100) + "%)";
UI.progressBar.value = Math.round(p.ratio * 100);
var moduleData = currentModuleData();
UI.currentText.text = moduleData
? ("現在: " + Session.lessonId + " / " + moduleData.id + " " +
moduleData.title)
: "現在: （未選択）";
}

function refreshModuleList() {
if (!UI.moduleList) { return;}
var lesson = currentLessonData();
UI.moduleList.removeAll();
if (!lesson) { return;}
var selectIndex = -1;
for (var i = 0; i < lesson.modules.length; i++) {
var m = lesson.modules[i];
var item = UI.moduleList.add(
"item", statusMark(m) + " " + m.id + " " + m.title);
item.moduleId = m.id;
if (m.id === Session.moduleId) { selectIndex = i;}
}
if (selectIndex >= 0) {
UI.moduleList.selection = selectIndex;
}
}

// 達成条件1件の状態マーカー:
// ［未確認］まだ「確認する」を押していない /［合格］/［未達成］/
// ［要確認］MANUAL・VISUAL・未実装で本人の目視確認が必要な状態。
// 手動完了で Module が CLEARED になった場合は、本人確認済みとして
// ［合格］に読み替える。
function conditionMarker(result, moduleStatus) {
if (!result) { return "［未確認］";}
if (result.status === "PASS") { return "［合格］";}
if (result.status === "FAIL") { return "［未達成］";}
if (moduleStatus === "CLEARED") { return "［合格］";}
return "［要確認］";
}

function buildConditionsText(moduleData, results, status) {
var lines = [];
var conditions = moduleData.clear_conditions || [];
for (var i = 0; i < conditions.length; i++) {
var c = conditions[i];
var result = (results && i < results.length)? results[i]: null;
var tag = c.type;
if (c.type === "VISUAL") { tag = "VISUAL（本人確認）";}
lines.push(conditionMarker(result, status) + " [" + tag + "] " +
(c.description || ""));
if (c.checklist) {
for (var j = 0; j < c.checklist.length; j++) {
lines.push("　　- " + c.checklist[j]);
}
}
}
if (lines.length === 0) { return "（条件なし）";}
if (!results) {
lines.push("（「確認する」を押すと、各条件の状態がここに表示されます）");
}
return lines.join("\n");
}

function conditionsText(moduleData) {
var status = moduleStatus(
moduleData.lesson_id || lessonIdOfModule(moduleData.id),
moduleData.id);
return buildConditionsText(moduleData, Session.lastResults, status);
}

// やること: 全手順を番号付きで一覧表示する。
// 現在の手順は ▶、終わった手順は ✓、これからの手順は ・。
function buildStepsText(moduleData, currentIndex, completedMap) {
var steps = moduleData.steps || [];
if (steps.length === 0) { return "（手順の記載がありません）";}
var lines = [];
for (var i = 0; i < steps.length; i++) {
var mark = "・";
if (completedMap) {
if (completedMap[i]) { mark = "✓";}
else if (i === currentIndex) { mark = "▶";}
} else {
if (i < currentIndex) { mark = "✓";}
else if (i === currentIndex) { mark = "▶";}
}
lines.push(mark + " " + (i + 1) + ". " +
(steps[i].instruction || ""));
}
return lines.join("\n");
}

// ------------------------------------------------------------------
// 手順の自動検知（「やったら進む」の見える化）
// ExtendScript には選択変更イベントが無く、app.scheduleTask による
// タイマー監視はパネル終了時などに不安定になりやすいため、常時監視は
// しない。代わりに、パネル操作のたび（「自動チェックを更新」
// 「操作先を表示」「確認する」など）に現在状態を評価し、
// 手順完了を検知したら✓を付けて次の手順へ進める。
// Module の最終判定は従来どおり「確認する」のバリデータが行う。
// ------------------------------------------------------------------
function detectStep(step, lessonId) {
var none = { detectable: false, detected: false, howToTell: ""};
if (!step) { return none;}
try {
var action = step.expected_action || "";
if (step.focus && step.focus.kind === "comp") {
var comp = findCompItemByName(step.focus.name);
var active = activeComp();
return {
detectable: true,
detected: !!(comp && active && active === comp),
howToTell: "コンポジション「" + step.focus.name +
"」が開かれていること"
};
}
if (step.focus && step.focus.kind === "layer") {
var lcomp = findCompItemByName(step.focus.comp);
var layer = lcomp ? findLayerInComp(lcomp, step.focus.name) : null;
if (action.indexOf("SELECT") >= 0) {
return {
detectable: true,
detected: !!(layer && layer.selected === true),
howToTell: "レイヤー「" + step.focus.name +
"」が選択されていること"
};
}
return {
detectable: true,
detected: !!layer,
howToTell: "レイヤー「" + step.focus.name +
"」がコンポジション「" + step.focus.comp + "」にあること"
};
}
if (action.indexOf("SAVE") >= 0) {
var saved = (typeof app !== "undefined" && app.project) ?
(app.project.file !== null && app.project.file !== undefined) : false;
return {
detectable: true,
detected: saved,
howToTell: "プロジェクトが保存されていること"
};
}
if (action.indexOf("PRACTICE_COMP") >= 0 && lessonId) {
var practiceName = "PL_" + lessonId;
var pcomp = findCompItemByName(practiceName);
if (action.indexOf("OPEN") >= 0) {
var pactive = activeComp();
return {
detectable: true,
detected: !!(pcomp && pactive && pactive === pcomp),
howToTell: "練習コンポ「" + practiceName + "」が開かれていること"
};
}
return {
detectable: true,
detected: !!pcomp,
howToTell: "練習コンポ「" + practiceName + "」が用意されていること"
};
}
if (action.indexOf("NEW_COMP") >= 0 ||
action.indexOf("CREATE_COMP") >= 0) {
return {
detectable: true,
detected: countProjectItems("comp") > 0,
howToTell: "コンポジションが用意されていること"
};
}
} catch (e) {
return none;
}
return none;
}

// 自動で次へ進めてよいか（未達成→達成の遷移だけを対象にする）
function shouldAutoAdvance(detection, baselineDetected, alreadyCompleted) {
return !!(detection && detection.detectable && detection.detected &&
!baselineDetected && !alreadyCompleted);
}

function nextIncompleteIndex(moduleData, completedMap, fromIndex) {
var steps = moduleData.steps || [];
var i;
for (i = fromIndex + 1; i < steps.length; i++) {
if (!completedMap[i]) { return i;}
}
for (i = 0; i <= fromIndex && i < steps.length; i++) {
if (!completedMap[i]) { return i;}
}
return -1;
}

function allStepsCompleted(moduleData) {
var steps = moduleData.steps || [];
if (steps.length === 0) { return true;}
for (var i = 0; i < steps.length; i++) {
if (!Session.completedSteps[i]) { return false;}
}
return true;
}

// 現在手順の自動検知を更新する。検知したら✓を付けて次へ進める。
// 戻り値は（進めた場合は新しい現在手順の）検知結果。
function applyAutoDetection() {
var none = { detectable: false, detected: false, howToTell: ""};
var moduleData = currentModuleData();
if (!moduleData || !isStarted(moduleData)) { return none;}
var steps = moduleData.steps || [];
if (steps.length === 0) { return none;}
if (Session.stepIndex >= steps.length) {
Session.stepIndex = steps.length - 1;
}
var detection = detectStep(steps[Session.stepIndex], Session.lessonId);
if (shouldAutoAdvance(detection, Session.stepBaselineDetected,
!!Session.completedSteps[Session.stepIndex])) {
var finished = Session.stepIndex;
Session.completedSteps[finished] = true;
var next = nextIncompleteIndex(moduleData, Session.completedSteps,
finished);
if (next >= 0) {
Session.stepNotice = "手順 " + (finished + 1) +
" ができました ✓ 次の手順へ進みます。";
activateStep(next);
detection = detectStep(steps[Session.stepIndex], Session.lessonId);
} else {
Session.stepNotice =
"全ての手順が終わりました。「確認する」を押してください。";
}
}
return detection;
}

function buildHowToTell(step, detection) {
if (detection && detection.howToTell) { return detection.howToTell;}
return "操作が終わったら下の「確認する」を押してください。" +
"達成条件に［合格］が付いたらできています。";
}

function buildAutoCheckText(detection, baselineDetected, currentCompleted) {
if (!detection || !detection.detectable) {
return "自動チェック: この手順は自動で見分けられません。" +
"できたら「次の手順へ」を押してください。";
}
if (detection.detected && currentCompleted) {
return "自動チェック: できています ✓";
}
if (detection.detected && baselineDetected) {
return "自動チェック: すでにできている状態です。" +
"内容を確認したら「次の手順へ」で進めます。";
}
if (detection.detected) {
return "自動チェック: できています ✓";
}
return "自動チェック: まだです" +
"（操作したら「自動チェックを更新」を押してください）";
}

function buildNowCardHeader(moduleData, stepIndex) {
var steps = moduleData.steps || [];
if (steps.length === 0) { return "いまやること";}
return "いまやること（手順 " + (stepIndex + 1) + " / " +
steps.length + "）";
}

// 確認結果の表示文（次に何をすればよいかまで含める）
function buildResultsText(results, summary) {
if (!results) {
return "まだ確認していません。「確認する」を押してください。";
}
var marks = {
PASS: "○", FAIL: "×", MANUAL_PENDING: "△",
NOT_IMPLEMENTED: "△"
};
var lines = [];
for (var i = 0; i < results.length; i++) {
var r = results[i];
var line = (marks[r.status] || "?") + " " + r.message;
if (r.degraded_from === "VISUAL") {
line += "（VISUAL判定は本人確認に読み替えます）";
}
lines.push(line);
if (r.checklist && r.checklist.length > 0) {
lines.push("　確認項目:");
for (var j = 0; j < r.checklist.length; j++) {
lines.push("　　- " + r.checklist[j]);
}
}
}
if (summary === "PASS") {
lines.push("→ Clearしました！「次のModuleへ」を押してください。");
} else if (summary === "MANUAL_PENDING") {
lines.push("→ 自動判定は通過しました。確認項目を自分の目で" +
"確かめたら「手動で完了にする」を押してください。");
} else {
lines.push("→ まだ条件を満たしていません。× の項目を直して" +
"もう一度「確認する」を押してください。");
}
return lines.join("\n");
}

// 初回スタート画面の本文
function buildStartScreenText(firstModule) {
var lines = [];
lines.push("CG PRACTICAL LAB — After Effects編へようこそ");
lines.push("");
lines.push("この教材は、After Effectsを実際に操作しながら" +
"モーショングラフィックスと映像合成の基礎を学ぶチュートリアルです。" +
"ガイドの指示どおりに操作し、結果をその場で確認しながら進めます。" +
"進捗はこのPCの中だけに保存されます。");
lines.push("");
lines.push("進め方は3ステップです");
lines.push("1. 「いまやること」に表示された手順を、After Effectsで操作します。");
lines.push("2. できたら「確認する」を押します。達成条件に［合格］が付いたら成功です。");
lines.push("3. 「次の手順へ」や「次のModuleへ」で先へ進みます。" +
"手順によっては「自動チェックを更新」で✓が付きます。");
lines.push("");
lines.push("練習はProject内の「PL_Practice」フォルダの中だけで行います。" +
"既存の素材には触れません。");
if (firstModule) {
lines.push("");
lines.push("まずは " + firstModule.id + "「" + firstModule.title +
"」から始めます。");
}
return lines.join("\n");
}

// ------------------------------------------------------------------
// 操作先ハイライト（手順の focus 定義から対象を開く/選ぶ）
// focus: {"kind":"comp","name":コンポ名} … そのコンポをビューアで開く
//        {"kind":"layer","comp":コンポ名,"name":レイヤー名}
//          … コンポを開き、そのレイヤーを選択する
// 対象が見つからない場合は例外を投げず、理由をメッセージで返す。
// ------------------------------------------------------------------
function findCompItemByName(name) {
if (typeof app === "undefined" ||!app.project ||!name) { return null;}
try {
for (var i = 1; i <= app.project.numItems; i++) {
var item = app.project.item(i);
if (item instanceof CompItem && item.name === name) { return item;}
}
} catch (e) { return null;}
return null;
}

function findLayerInComp(comp, name) {
if (!comp ||!name) { return null;}
try {
for (var i = 1; i <= comp.numLayers; i++) {
var layer = comp.layer(i);
if (layer && layer.name === name) { return layer;}
}
} catch (e) { return null;}
return null;
}

function resolveFocusTarget(focus) {
if (!focus ||!focus.kind) {
return { ok: false, comp: null, layer: null,
message: "この手順には操作先の指定がありません"};
}
if (focus.kind === "comp") {
var comp = findCompItemByName(focus.name);
if (!comp) {
return { ok: false, comp: null, layer: null,
message: "コンポジション「" + focus.name +
"」が見つかりません。先に「練習コンポ作成」で用意してください。"};
}
return { ok: true, comp: comp, layer: null,
message: "コンポジション「" + focus.name + "」を開きました"};
}
if (focus.kind === "layer") {
var lcomp = findCompItemByName(focus.comp);
if (!lcomp) {
return { ok: false, comp: null, layer: null,
message: "コンポジション「" + focus.comp +
"」が見つかりません。先に「練習コンポ作成」で用意してください。"};
}
var layer = findLayerInComp(lcomp, focus.name);
if (!layer) {
return { ok: false, comp: null, layer: null,
message: "レイヤー「" + focus.name + "」がコンポジション「" +
focus.comp + "」に見つかりません。" +
"手順どおりに作成できているか確認してください。"};
}
return { ok: true, comp: lcomp, layer: layer,
message: "レイヤー「" + focus.name + "」を選択しました"};
}
return { ok: false, comp: null, layer: null,
message: "未対応の操作先指定です（kind: " + focus.kind + "）"};
}

function applyFocus(focus) {
var resolved = resolveFocusTarget(focus);
if (!resolved.ok) { return resolved;}
try {
resolved.comp.openInViewer();
if (resolved.layer) {
for (var i = 1; i <= resolved.comp.numLayers; i++) {
try { resolved.comp.layer(i).selected = false;}
catch (e1) { /* 選択解除できないレイヤーは無視 */ }
}
resolved.layer.selected = true;
}
} catch (e) {
return { ok: false, comp: null, layer: null,
message: "操作先を表示できませんでした（" + e.toString() + "）"};
}
return resolved;
}

function setSectionVisible(label, control, visible) {
try { if (label) { label.visible = visible;}} catch (e) {}
try { if (control) { control.visible = visible;}} catch (e) {}
try {
if (UI.rootPanel) { UI.rootPanel.layout.layout(true);}
} catch (e) {}
}

function relayoutPanel() {
try {
if (UI.rootPanel) { UI.rootPanel.layout.layout(true);}
} catch (e) {}
}

// 折りたたみセクション（ScriptUIには Foldout が無いため
// トグルボタン＋表示切替で実現する）
function makeFoldout(parent, key, title, height, defaultOpen) {
var group = parent.add("group");
group.orientation = "column";
group.alignChildren = ["fill", "top"];
group.spacing = 2;
var btn = group.add("button", undefined, title);
btn.alignment = ["fill", "top"];
var text = makeText(group, "", height);
UI.foldouts[key] = {
group: group, btn: btn, text: text,
title: title, open:!!defaultOpen
};
btn.onClick = function () {
var f = UI.foldouts[key];
f.open =!f.open;
updateFoldout(key);
relayoutPanel();
};
updateFoldout(key);
return UI.foldouts[key];
}

function updateFoldout(key) {
var f = UI.foldouts[key];
if (!f) { return;}
f.btn.text = (f.open? "▼ ": "▶ ") + f.title;
var hasText = f.text.text && f.text.text.length > 0;
f.text.visible = f.open && hasText;
}

function updateAllFoldouts() {
for (var key in UI.foldouts) {
if (UI.foldouts.hasOwnProperty(key)) { updateFoldout(key);}
}
}

function resultsText() {
if (!Session.lastResults) {
var moduleData = currentModuleData();
if (moduleData && moduleStatus(Session.lessonId, moduleData.id) ===
"CLEARED") {
return "Clear済みです。「次のModuleへ」を押してください。";
}
return buildResultsText(null, null);
}
return buildResultsText(Session.lastResults, Session.lastSummary);
}

function statusLabel(status) {
if (status === "CLEARED") { return "Clear済み";}
if (status === "IN_PROGRESS") { return "進行中";}
return "未着手";
}

// 初回スタート画面の表示切替（進捗が無い間だけ出す）
function refreshStartScreen() {
if (!UI.startGroup) { return;}
var show =!hasAnyProgress() &&!Session.startDismissed;
UI.startGroup.visible = show;
if (UI.mainGroup) { UI.mainGroup.visible =!show;}
if (show && Catalog && Catalog.lessons.length > 0) {
var lesson = loadLesson(Catalog.lessons[0].id);
var first = (lesson && lesson.modules.length > 0)?
lesson.modules[0]: null;
UI.startText.text = buildStartScreenText(first);
if (first) {
UI.startBtn.text = first.id + "「" + first.title + "」を始める";
}
}
relayoutPanel();
}

function refreshGuide() {
var moduleData = currentModuleData();
if (!UI.moduleTitle) { return;}
if (!moduleData) {
UI.moduleTitle.text = "Module が選択されていません";
UI.nowHeader.text = "いまやること";
UI.nowStepText.text = "";
UI.locationText.text = "";
UI.howToTellText.text = "";
UI.hintText.text = "";
UI.autoCheckText.text = "";
UI.stepNoticeText.text = "";
UI.stepCountText.text = "";
UI.startModuleBtn.visible = false;
UI.checkBtn.enabled = false;
UI.manualBtn.enabled = false;
UI.retryBtn.enabled = false;
UI.moduleResetBtn.enabled = false;
UI.nextModuleBtn.enabled = false;
UI.prevStepBtn.enabled = false;
UI.nextStepBtn.enabled = false;
UI.focusBtn.enabled = false;
UI.autoRefreshBtn.enabled = false;
UI.conditionsText.text = "";
UI.resultText.text = "";
UI.foldouts.objective.text.text = "";
UI.foldouts.explanation.text.text = "";
UI.foldouts.steps.text.text = "";
UI.foldouts.notes.text.text = "";
updateAllFoldouts();
return;
}
var entry = moduleEntry(Session.lessonId, moduleData.id);
var status = moduleStatus(Session.lessonId, moduleData.id);
var started = status!== "NOT_STARTED";
UI.moduleResetBtn.enabled = true;
UI.moduleTitle.text = moduleData.id + " " + moduleData.title +
"［" + statusLabel(status) + "］（試行 " + entry.attempts + " 回）";
UI.conditionsText.text = conditionsText(moduleData);
UI.foldouts.objective.text.text = moduleData.objective || "";
UI.foldouts.explanation.text.text = moduleData.explanation || "";
UI.foldouts.steps.text.text = buildStepsText(moduleData,
started ? Session.stepIndex : -1, Session.completedSteps);
var notes = moduleData.notes || "";
UI.foldouts.notes.text.text = notes;
UI.foldouts.notes.group.visible = notes.length > 0;
var steps = moduleData.steps || [];
if (!started) {
UI.nowHeader.text = "いまやること";
UI.nowStepText.text =
"このModuleはまだ始まっていません。始める前に内容を確認できます。\n" +
"目標: " + (moduleData.objective || "") + "\n" +
"進め方: 手順を操作する →「確認する」→「次の手順へ」／「次のModuleへ」";
UI.locationText.text = "";
UI.howToTellText.text = "";
UI.hintText.text = "";
UI.autoCheckText.text = "";
UI.stepNoticeText.text = "";
UI.stepCountText.text = "";
UI.startModuleBtn.visible = true;
UI.startModuleBtn.enabled = true;
UI.checkBtn.enabled = false;
UI.manualBtn.enabled = false;
UI.retryBtn.enabled = false;
UI.nextModuleBtn.enabled = false;
UI.prevStepBtn.enabled = false;
UI.nextStepBtn.enabled = false;
UI.focusBtn.enabled = false;
UI.autoRefreshBtn.enabled = false;
UI.resultText.text = "「このModuleを始める」を押すと、手順が表示されます。";
updateAllFoldouts();
relayoutPanel();
return;
}
UI.startModuleBtn.visible = false;
var detection = applyAutoDetection();
UI.nowHeader.text = buildNowCardHeader(moduleData, Session.stepIndex);
if (steps.length > 0) {
var step = steps[Session.stepIndex];
UI.nowStepText.text = step.instruction || "";
UI.locationText.text = "";
UI.howToTellText.text = "見分け方: " + buildHowToTell(step, detection);
UI.hintText.text = step.hint? ("ヒント: " + step.hint): "";
UI.autoCheckText.text = buildAutoCheckText(detection,
Session.stepBaselineDetected,
!!Session.completedSteps[Session.stepIndex]);
UI.focusBtn.enabled =!!step.focus;
UI.stepCountText.text = "手順 " + (Session.stepIndex + 1) +
" / " + steps.length;
} else {
UI.nowStepText.text = "（手順の記載がありません）";
UI.locationText.text = "";
UI.howToTellText.text = "見分け方: " + buildHowToTell(null, detection);
UI.hintText.text = "";
UI.autoCheckText.text = "";
UI.focusBtn.enabled = false;
UI.stepCountText.text = "手順 0 / 0";
}
UI.stepNoticeText.text = Session.stepNotice || "";
UI.foldouts.steps.text.text = buildStepsText(moduleData,
Session.stepIndex, Session.completedSteps);
UI.prevStepBtn.enabled = Session.stepIndex > 0;
UI.nextStepBtn.enabled =!allStepsCompleted(moduleData);
UI.autoRefreshBtn.enabled = true;
UI.checkBtn.enabled = status!== "CLEARED";
UI.manualBtn.enabled = status!== "CLEARED" &&
!!moduleData.allow_manual_completion &&
Session.lastSummary === "MANUAL_PENDING";
UI.retryBtn.enabled = true;
var lesson = currentLessonData();
var idx = -1;
if (lesson) {
for (var i = 0; i < lesson.modules.length; i++) {
if (lesson.modules[i].id === moduleData.id) { idx = i;}
}
}
UI.nextModuleBtn.enabled = status === "CLEARED" && lesson &&
idx >= 0 && idx < lesson.modules.length - 1;
UI.resultText.text = resultsText();
updateAllFoldouts();
relayoutPanel();
}

function refreshAll() {
refreshStorageWarning();
refreshHeader();
refreshModuleList();
refreshGuide();
refreshStartScreen();
}

// 「次の手順へ」の手動進行（現在手順を完了として次へ）
function manualAdvanceStep() {
var moduleData = currentModuleData();
if (!moduleData) { return;}
Session.completedSteps[Session.stepIndex] = true;
var next = nextIncompleteIndex(moduleData, Session.completedSteps,
Session.stepIndex);
if (next >= 0) {
Session.stepNotice = "";
activateStep(next);
} else {
Session.stepNotice =
"全ての手順が終わりました。「確認する」を押してください。";
}
refreshGuide();
}

function selectLesson(lessonId) {
Session.lessonId = lessonId;
var lesson = loadLesson(lessonId);
Session.moduleId = null;
if (lesson && lesson.modules.length > 0) {
// 最初の未Clear（解放済み）を選ぶ。開始はしない。
var pick = lesson.modules[0];
for (var i = 0; i < lesson.modules.length; i++) {
var candidate = lesson.modules[i];
if (moduleStatus(lessonId, candidate.id)!== "CLEARED" &&
isUnlocked(candidate)) {
pick = candidate;
break;
}
}
Session.moduleId = pick.id;
}
resetStepState();
refreshAll();
}

function selectModule(moduleId) {
var moduleData = findModule(Session.lessonId, moduleId);
if (!moduleData) { return;}
if (!isUnlocked(moduleData)) {
UI.resultText.text =
"この Module はまだ解放されていません。" +
"前の Module を Clear してください。";
refreshModuleList();
return;
}
// 選択しただけでは開始しない（「このModuleを始める」で開始する）
Session.moduleId = moduleId;
resetStepState();
refreshAll();
}

function gotoNextModule() {
var lesson = currentLessonData();
if (!lesson) { return;}
for (var i = 0; i < lesson.modules.length - 1; i++) {
if (lesson.modules[i].id === Session.moduleId) {
selectModule(lesson.modules[i + 1].id);
startCurrentModule();
return;
}
}
}

function makeText(parent, text, height, bold) {
var t = parent.add("edittext", undefined, text, { multiline: true});
t.alignment = ["fill", "top"];
t.preferredSize = [-1, height];
return t;
}

function makeLabel(parent, text) {
var t = parent.add("statictext", undefined, text);
t.alignment = ["fill", "top"];
return t;
}

function buildUI(thisObj) {
var panel = (typeof Panel !== "undefined" && thisObj instanceof Panel)
? thisObj
: new Window("palette", "CG PRACTICAL LAB " + PANEL_VERSION, undefined,
{ resizeable: true});
panel.orientation = "column";
panel.alignChildren = ["fill", "top"];
panel.spacing = 6;
panel.margins = 8;
UI.foldouts = {};

makeLabel(panel, "CG PRACTICAL LAB — After Effects 編 " + PANEL_VERSION);
UI.progressBar = panel.add("progressbar", undefined, 0, 100);
UI.progressBar.alignment = ["fill", "top"];
UI.progressText = makeLabel(panel, "全体進捗: -");
UI.currentText = makeLabel(panel, "現在: （未選択）");

// 保存まわりの警告（書き込み許可がオフ・保存失敗・復旧通知）。
// 通常時は隠れており、問題があるときだけ表示される。
UI.storageGroup = panel.add("group");
UI.storageGroup.orientation = "column";
UI.storageGroup.alignChildren = ["fill", "top"];
UI.storageGroup.spacing = 4;
UI.storageText = makeText(UI.storageGroup, "", 150);
UI.storageBtnRow = UI.storageGroup.add("group");
UI.storageBtnRow.orientation = "row";
UI.storageBtnRow.alignChildren = ["fill", "center"];
UI.storagePrefsBtn = UI.storageBtnRow.add("button", undefined,
"環境設定を開く");
UI.storageRecheckBtn = UI.storageBtnRow.add("button", undefined,
"もう一度検査する");
UI.storagePrefsBtn.onClick = function () {
openScriptingPreferences();
};
UI.storageRecheckBtn.onClick = function () {
recheckStorage();
};
UI.storageGroup.visible = false;

// 初回スタート画面（進捗が無い間だけ表示する）
UI.startGroup = panel.add("group");
UI.startGroup.orientation = "column";
UI.startGroup.alignChildren = ["fill", "top"];
UI.startGroup.spacing = 4;
UI.startText = makeText(UI.startGroup, "", 190);
UI.startBtn = UI.startGroup.add("button", undefined, "学習を始める");
UI.startBtn.alignment = ["fill", "top"];
UI.startBtn.preferredSize = [-1, 36];
UI.startBtn.onClick = function () {
Session.startDismissed = true;
if (Catalog && Catalog.lessons.length > 0) {
selectLesson(Catalog.lessons[0].id);
startCurrentModule();
} else {
refreshAll();
}
};
UI.browseBtn = UI.startGroup.add("button", undefined, "Lesson一覧から選ぶ");
UI.browseBtn.alignment = ["fill", "top"];
UI.browseBtn.onClick = function () {
Session.startDismissed = true;
refreshAll();
};

UI.mainGroup = panel.add("group");
UI.mainGroup.orientation = "column";
UI.mainGroup.alignChildren = ["fill", "top"];
UI.mainGroup.spacing = 6;
UI.rootPanel = panel;
UI.moduleTitle = makeLabel(UI.mainGroup, "Module");

// 「いまやること」カード（最上部。現在の手順1件＋見分け方＋
// 大きな「確認する」＋結果＋次へボタン）
var card = UI.mainGroup.add("panel", undefined, "いまやること");
card.orientation = "column";
card.alignChildren = ["fill", "top"];
card.spacing = 4;
card.margins = 8;
UI.nowHeader = makeLabel(card, "いまやること");
UI.nowStepText = makeText(card, "", 54);
UI.locationText = makeLabel(card, "");
UI.howToTellText = makeText(card, "", 36);
UI.hintText = makeText(card, "", 36);
UI.autoCheckText = makeText(card, "", 30);
UI.stepNoticeText = makeLabel(card, "");
UI.startModuleBtn = card.add("button", undefined, "このModuleを始める");
UI.startModuleBtn.alignment = ["fill", "top"];
UI.startModuleBtn.preferredSize = [-1, 36];
UI.startModuleBtn.onClick = function () {
startCurrentModule();
};
var stepNav = card.add("group");
stepNav.orientation = "row";
stepNav.alignChildren = ["left", "center"];
UI.prevStepBtn = stepNav.add("button", undefined, "前の手順へ");
UI.nextStepBtn = stepNav.add("button", undefined, "次の手順へ");
UI.stepCountText = stepNav.add("statictext", undefined, "手順 0 / 0");
UI.prevStepBtn.onClick = function () {
if (Session.stepIndex > 0) {
Session.stepNotice = "";
activateStep(Session.stepIndex - 1);
refreshGuide();
}
};
UI.nextStepBtn.onClick = function () {
manualAdvanceStep();
};
var focusRow = card.add("group");
focusRow.orientation = "row";
focusRow.alignChildren = ["fill", "center"];
UI.focusBtn = focusRow.add("button", undefined, "操作先を表示");
UI.autoRefreshBtn = focusRow.add("button", undefined, "自動チェックを更新");
UI.focusBtn.onClick = function () {
var moduleData = currentModuleData();
if (!moduleData) { return;}
var steps = moduleData.steps || [];
var step = steps[Session.stepIndex];
if (!step ||!step.focus) { return;}
var res = applyFocus(step.focus);
refreshGuide();
var message = res.message;
if (Session.stepNotice) {
message += "\n" + Session.stepNotice;
}
if (Session.lastResults) {
message += "\n" + resultsText();
}
UI.resultText.text = message;
};
UI.autoRefreshBtn.onClick = function () {
refreshGuide();
};
UI.checkBtn = card.add("button", undefined, "確認する");
UI.checkBtn.alignment = ["fill", "top"];
UI.checkBtn.preferredSize = [-1, 36];
UI.checkBtn.onClick = function () {
checkCurrentModule();
refreshAll();
};
UI.resultText = makeText(card, "", 68);
var actions = card.add("group");
actions.orientation = "row";
actions.alignChildren = ["fill", "center"];
UI.manualBtn = actions.add("button", undefined, "手動で完了にする");
UI.retryBtn = actions.add("button", undefined, "やり直す");
UI.nextModuleBtn = actions.add("button", undefined, "次のModuleへ");
UI.manualBtn.onClick = function () {
var res = manualCompleteCurrentModule();
if (!res.ok && res.reason === "not_allowed") {
UI.resultText.text =
"この Module は自動判定のみで、手動完了はできません。";
return;
}
if (!res.ok && res.reason === "auto_fail") {
refreshAll();
UI.resultText.text = resultsText() +
"\n→ 自動判定で × があるため、手動で完了できません。";
return;
}
refreshAll();
};
UI.retryBtn.onClick = function () {
retryCurrentModule();
refreshAll();
};
UI.nextModuleBtn.onClick = function () {
gotoNextModule();
};
makeLabel(card, "進め方: いまやることを操作 →「確認する」→「次の手順へ」／「次のModuleへ」");

// 達成条件チェックリスト（常時表示）
makeLabel(UI.mainGroup, "");
UI.conditionsText = makeText(UI.mainGroup, "", 68);

// Lesson / Module の選択
makeLabel(UI.mainGroup, "Lesson");
UI.lessonDropdown = UI.mainGroup.add("dropdownlist", undefined, []);
UI.lessonDropdown.alignment = ["fill", "top"];
UI.lessonDropdown.onChange = function () {
if (this.selection) {
selectLesson(this.selection.lessonId);
}
};
makeLabel(UI.mainGroup, "Module 一覧");
UI.moduleList = UI.mainGroup.add("listbox", undefined, [],
{ multiselect: false});
UI.moduleList.alignment = ["fill", "top"];
UI.moduleList.preferredSize = [-1, 100];
UI.moduleList.onChange = function () {
if (this.selection && this.selection.moduleId &&
this.selection.moduleId!== Session.moduleId) {
selectModule(this.selection.moduleId);
}
};

// 目標・解説・全手順・注意事項は折りたたみ
makeFoldout(UI.mainGroup, "objective", "目標", 36, false);
makeFoldout(UI.mainGroup, "explanation", "解説", 52, false);
makeFoldout(UI.mainGroup, "steps", "全手順", 96, true);
makeFoldout(UI.mainGroup, "notes", "注意事項", 36, false);

makeLabel(UI.mainGroup, "PL_Practice フォルダ内に隔離されます");
var practice = UI.mainGroup.add("group");
practice.orientation = "row";
practice.alignChildren = ["fill", "center"];
var folderBtn = practice.add("button", undefined, "練習フォルダ準備");
var compBtn = practice.add("button", undefined, "練習コンポ作成");
var resetBtn = practice.add("button", undefined, "練習リセット");
folderBtn.onClick = function () {
ensurePracticeFolder();
UI.resultText.text =
"練習フォルダ PL_Practice を用意しました。";
};
compBtn.onClick = function () {
if (Session.lessonId) {
createPracticeComp(Session.lessonId);
refreshGuide();
UI.resultText.text = "練習コンポ PL_" + Session.lessonId +
" を作成（または開き）ました。" +
(Session.stepNotice? ("\n" + Session.stepNotice): "");
}
};
resetBtn.onClick = function () {
if (confirm("PL_Practice フォルダの中身だけを削除します。" +
"フォルダ外の素材には触れません。続けますか？")) {
var removed = resetPractice();
UI.resultText.text = "練習環境をリセットしました（" +
removed + " 件を削除）。";
}
};
UI.moduleResetBtn = UI.mainGroup.add("button", undefined,
"このModuleの練習コンポを初期状態に戻す");
UI.moduleResetBtn.alignment = ["fill", "top"];
UI.moduleResetBtn.onClick = function () {
if (!Session.lessonId || !Session.moduleId) { return;}
var compName = practiceCompName(Session.lessonId);
if (!confirm("現在のModuleの練習コンポ「" + compName +
"」を削除して、空の状態で作り直します。\n" +
"進捗の記録（Clearや試行回数）は消えません。続けますか？")) {
return;
}
var res = rebuildPracticeComp(Session.lessonId);
if (res.ok) {
resetModulePracticeState();
refreshAll();
UI.resultText.text = res.message +
"（削除した旧コンポ: " + res.removed + " 件）。" +
"手順1からやり直せます。進捗の記録はそのままです。";
} else {
UI.resultText.text = res.message;
}
};

panel.onResizing = panel.onResize = function () {
this.layout.resize();
};
return panel;
}

function initData() {
// 先に書き込み許可を検査する（失敗してもパネルは開く）。
// 検査結果はパネル上部の警告表示に反映される。
probeWriteAccess();
Catalog = loadCatalog();
loadProgress();
}

function populateLessons(panel) {
UI.lessonDropdown.removeAll();
if (!Catalog) {
var item = UI.lessonDropdown.add(
"item", "（catalog.json が見つかりません）");
item.lessonId = null;
return;
}
for (var i = 0; i < Catalog.lessons.length; i++) {
var entry = Catalog.lessons[i];
var it = UI.lessonDropdown.add(
"item", entry.id + " " + (entry.title || ""));
it.lessonId = entry.id;
}
if (Catalog.lessons.length > 0) {
UI.lessonDropdown.selection = 0;
selectLesson(Catalog.lessons[0].id);
}
}

// ------------------------------------------------------------------
// 起動
// ScriptUI Panels 配置時（this が Panel）はドッキング可能パネル、
// 「スクリプトファイルを実行」からの直接実行時はパレット
// ウィンドウとして開く。管理者権限なしでも後者で使える。
// ------------------------------------------------------------------
function decideLaunchMode(hostIsPanel, hasWindow, hasApp, noUi) {
if (noUi) { return "none";}
if (hostIsPanel) { return "panel";}
if (hasWindow && hasApp) { return "palette";}
return "none";
}

var API = {
JSON: CPL_JSON,
PANEL_VERSION: PANEL_VERSION,
compareValues: compareValues,
probeWriteAccess: probeWriteAccess,
evaluateWriteProbe: evaluateWriteProbe,
scriptingWritePrefValue: scriptingWritePrefValue,
buildWritePermissionText: buildWritePermissionText,
buildSaveFailureText: buildSaveFailureText,
buildStorageWarningText: buildStorageWarningText,
parseProgressText: parseProgressText,
normalizeProgressData: normalizeProgressData,
shouldRotateBackup: shouldRotateBackup,
chooseProgressSource: chooseProgressSource,
writeProgressWithBackup: writeProgressWithBackup,
practiceCompName: practiceCompName,
isPracticeCompTarget: isPracticeCompTarget,
collectPracticeCompTargets: collectPracticeCompTargets,
rebuildPracticeComp: rebuildPracticeComp,
resetModulePracticeState: resetModulePracticeState,
decideLaunchMode: decideLaunchMode,
_getStorageHealth: function () { return StorageHealth;},
_setStorageHealth: function (obj) {
for (var k in obj) {
if (obj.hasOwnProperty(k)) { StorageHealth[k] = obj[k];}
}
},
evaluateCondition: evaluateCondition,
evaluateModule: evaluateModule,
summarizeResults: summarizeResults,
loadCatalog: loadCatalog,
loadLesson: loadLesson,
moduleStatus: moduleStatus,
isUnlocked: isUnlocked,
conditionMarker: conditionMarker,
buildConditionsText: buildConditionsText,
buildStepsText: buildStepsText,
findCompItemByName: findCompItemByName,
findLayerInComp: findLayerInComp,
resolveFocusTarget: resolveFocusTarget,
applyFocus: applyFocus,
loadProgress: loadProgress,
saveProgress: saveProgress,
lessonIdOfModule: lessonIdOfModule,
hasAnyProgress: hasAnyProgress,
isStarted: isStarted,
detectStep: detectStep,
shouldAutoAdvance: shouldAutoAdvance,
nextIncompleteIndex: nextIncompleteIndex,
allStepsCompleted: allStepsCompleted,
applyAutoDetection: applyAutoDetection,
buildHowToTell: buildHowToTell,
buildAutoCheckText: buildAutoCheckText,
buildNowCardHeader: buildNowCardHeader,
buildResultsText: buildResultsText,
buildStartScreenText: buildStartScreenText,
startCurrentModule: startCurrentModule,
_setSession: function (obj) {
for (var k in obj) {
if (obj.hasOwnProperty(k)) { Session[k] = obj[k];}
}
},
_getSession: function () { return Session;},
_setLessonsFolder: function (folder) {
_lessonsFolderCache = folder;
},
_setProgress: function (p) { Progress = p;},
_getProgress: function () { return Progress;}
};
if (typeof $!== "undefined" && $.global) {
$.global.CGPL = API;
}

var noUi = false;
try {
noUi = (typeof $!== "undefined" && $.global &&
$.global.CGPL_NO_UI === true);
} catch (e) { noUi = false;}

// ランチャー（CG_Practical_Lab_Launcher.jsx）が ScriptUI Panels
// 配置時に Panel を渡してくる場合はそれをホストとして使う。
// 使い終わったら消し、直接実行時に古い Panel を掴まないようにする。
var hostObj = thisObj;
try {
if (typeof $!== "undefined" && $.global &&
$.global.CGPL_PANEL_HOST) {
hostObj = $.global.CGPL_PANEL_HOST;
$.global.CGPL_PANEL_HOST = null;
}
} catch (e) { /* hostObj は thisObj のまま */ }

var launchMode = decideLaunchMode(
typeof Panel !== "undefined" && hostObj instanceof Panel,
typeof Window !== "undefined",
typeof app !== "undefined" && !!app,
noUi);

if (launchMode === "panel") {
try {
initData();
var builtPanel = buildUI(hostObj);
populateLessons(builtPanel);
builtPanel.layout.resize();
} catch (e) {
// パネル外環境（テスト等）では UI を起動しない
}
} else if (launchMode === "palette") {
try {
// 直接実行を繰り返してもパレットが増えないよう前回分を閉じる
try {
if ($.global.CGPL_PALETTE) {
$.global.CGPL_PALETTE.close();
$.global.CGPL_PALETTE = null;
}
} catch (e2) { /* 閉じられなくても新規に開く */ }
initData();
var palette = buildUI(hostObj);
populateLessons(palette);
palette.center();
palette.show();
try { $.global.CGPL_PALETTE = palette;} catch (e3) {}
} catch (e) {
// パネル外環境（テスト等）では UI を起動しない
}
}

})(this);
