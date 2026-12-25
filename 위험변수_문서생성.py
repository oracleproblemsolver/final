# [초보 안내] 판정.db 의 '위험변수' 표를 읽어 사람이 읽기 좋은 위험변수.md 문서(마크다운 표)를 만든다. 위험.py 를 먼저 실행해야 표가 있다.
"""판정.db 의 위험변수 테이블 → 위험변수.md (python 위험.py 를 먼저 실행)"""
# json: DB 값 해석
import json
# os: 경로
import os
# sqlite3: DB
import sqlite3

# 이 파일이 있는 폴더
여기 = os.path.dirname(os.path.abspath(__file__))


# main: 실행 시작
def main():
    # DB 를 읽기 전용으로 연다
    db = sqlite3.connect(f"file:{os.path.join(여기, '판정.db')}?mode=ro", uri=True)
    # 모든 행을 (키, 값) 으로 읽어 키 순서로 정렬
    행들 = sorted((k, json.loads(v)) for k, v in db.execute("SELECT key, value FROM 위험변수"))
    # 닫기
    db.close()
    # 문서 머리말과 표 머리
    줄 = ["# 위험 변수", "", "판정을 틀리게 만들 수 있는 변수를 예외 타입으로 선언하고 (`위험.py`), 판정틀과 일반 믹스인에서 실측한 결과입니다.",
         "일반 믹스인은 입력 구역만 같은 탐침으로 쟀습니다 (다른 구역의 같은 실수는 `비교실험.py`).", "",
         "| 구역 | 위험 | 변수 = 값 | 판정틀 (기대) | 일반 믹스인 |", "|---|---|---|---|---|"]
    # 행마다
    for k, v in 행들:
        # 키 '위험변수.구역.이름' 을 나눈다
        _, 구역, 이름 = k.split(".", 2)
        # 표 한 줄
        줄.append(f"| {구역} | {이름} | {v['변수']} = {v['값']} | {v['판정틀']} ({v['기대']}) | {v['일반믹스인'] or '—'} |")
    # 파일로 쓰기
    open(os.path.join(여기, "위험변수.md"), "w", encoding="utf-8").write("\n".join(줄) + "\n")
    # 몇 개 썼는지 출력
    print(f"위험변수.md: {len(행들)}개")


# 직접 실행했을 때만
if __name__ == "__main__":
    main()
