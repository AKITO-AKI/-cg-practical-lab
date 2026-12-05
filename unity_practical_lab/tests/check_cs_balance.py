#!/usr/bin/env python3
"""C# ソースの機械的整合性チェック（Unity / C# コンパイラ不要）。

状態機械でコメント・文字列・文字リテラルを正しく読み飛ばしながら、
括弧 {} () [] のバランスを数える。正規表現ベースの簡易チェックは
文字リテラル内の記号で誤検出するため、この方式を使う。

使い方:
    python3 tests/check_cs_balance.py [Editor フォルダのパス]
"""

import glob
import os
import sys


def scan(path):
    src = open(path, encoding="utf-8").read()
    i, n = 0, len(src)
    state = "code"
    depth = {"{": 0, "(": 0, "[": 0}
    line = 1
    while i < n:
        c = src[i]
        if c == "\n":
            line += 1
        if state == "code":
            if c == "/" and i + 1 < n and src[i + 1] == "/":
                state = "line_comment"
                i += 2
                continue
            if c == "/" and i + 1 < n and src[i + 1] == "*":
                state = "block_comment"
                i += 2
                continue
            if c == '"':
                state = "string"
                i += 1
                continue
            if c == "'":
                state = "char"
                i += 1
                continue
            if c in depth:
                depth[c] += 1
            elif c == "}":
                depth["{"] -= 1
            elif c == ")":
                depth["("] -= 1
            elif c == "]":
                depth["["] -= 1
            if depth["{"] < 0 or depth["("] < 0 or depth["["] < 0:
                return f"line {line}: 閉じ括弧が過剰です"
            i += 1
            continue
        if state == "line_comment":
            if c == "\n":
                state = "code"
            i += 1
            continue
        if state == "block_comment":
            if c == "*" and i + 1 < n and src[i + 1] == "/":
                state = "code"
                i += 2
                continue
            i += 1
            continue
        if state == "string":
            if c == "\\":
                i += 2
                continue
            if c == '"':
                state = "code"
            i += 1
            continue
        if state == "char":
            if c == "\\":
                i += 2
                continue
            if c == "'":
                state = "code"
            i += 1
            continue
    if state != "code":
        return f"終端状態が不正です: {state}"
    if any(v != 0 for v in depth.values()):
        return f"括弧が閉じていません: {depth}"
    return None


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    default_dir = os.path.normpath(os.path.join(
        here, "..", "com.cg-practical-lab.unity", "Editor"))
    target_dir = sys.argv[1] if len(sys.argv) > 1 else default_dir
    failed = 0
    for path in sorted(glob.glob(os.path.join(target_dir, "*.cs"))):
        problem = scan(path)
        status = "OK" if problem is None else f"NG: {problem}"
        if problem is not None:
            failed += 1
        print(f"{os.path.basename(path)}: {status}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
