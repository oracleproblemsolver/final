# 파이썬 원본(로봇/모델.py)으로 표본을 뽑는다 — 브라우저판(lib/로봇판정.js)이 같은 값을 내는지 비교용.  python3 프론트/시험/로봇표본_만들기.py
import json, os, random, sys
뿌리 = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, 뿌리)
from 로봇 import 모델 as M
R, e, δ, 답 = random.Random(1), M.기본환경, 0.006, []
for k in range(300):
    q = (R.uniform(-2.0, 1.0), R.uniform(0.1, 2.6)) if k % 3 else (R.uniform(-1.6, -1.0), R.uniform(0.6, 1.6))
    w = tuple(R.uniform(-1, 1) * 10 ** R.uniform(-2, 0.7) for _ in range(2))
    답.append({"q": q, "w": w, "끝": M.끝위치(e, q), "힘": M.참힘(e, q), "배율": [M.관절속도배율(e, w), M.끝속도배율(e, w), M.관절한계배율(e, q, w, δ), M.작업공간배율(e, q, w, δ), M.접촉힘배율(e, q, w, δ)], "역": M.역기구학속도(e, q, w)})
json.dump(답, open(os.path.join(뿌리, "프론트/시험/로봇표본.json"), "w"), ensure_ascii=False)
print(len(답), sum(min(x["배율"]) < 1 for x in 답), sum(min(x["배율"]) == 0 for x in 답))
