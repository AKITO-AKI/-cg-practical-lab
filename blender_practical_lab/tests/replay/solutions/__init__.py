"""Module ごとの解答スクリプト集約。

各 blNN.py が SOLUTIONS = {module_id: Solution} を定義する。
レッスン JSON とは別ファイルで、配布物（アドオン zip）には含めない。
"""

from . import (bl00, bl01, bl02, bl03, bl04, bl05, bl06, bl07, bl08,
               bl09, bl10, bl11, bl12, bl13, bl14, bl15, bl16, bl17,
               bl18, bl19, bl20, bl21, bl22, bl23, bl24, bl25, bl26,
               bl27, bl28, bl29, bl30, bl32)

SOLUTIONS = {}
for _mod in (bl00, bl01, bl02, bl03, bl04, bl05, bl06, bl07, bl08,
             bl09, bl10, bl11, bl12, bl13, bl14, bl15, bl16, bl17,
             bl18, bl19, bl20, bl21, bl22, bl23, bl24, bl25, bl26,
             bl27, bl28, bl29, bl30, bl32):
    SOLUTIONS.update(_mod.SOLUTIONS)
