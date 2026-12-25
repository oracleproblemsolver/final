# [초보 안내] 5계 안전틀 — 공간안전틀(2계)의 판정 순서(P1–P12)를 그대로 쓰고, 두 곳만 5계로 바꾼다.
#   P5 구동 확인: 지난 주기에 관절이 옮겨 간 양을 '계단 속도 × h' 대신 이동평균 구동기의 정확한 응답으로 (모델5.지난이동)
#      → 값튐·누적 잔차·명령 적분 참조가 필터 지연 때문에 오경보를 내지 않는다
#   P9 결정: 모델5.결정 — 이번 지령 + 제동 + 필터가 다 빠질 때까지를 5차 조각 다항식으로, 칸마다 테일러 + e 사다리 구간으로 인증
#   P9c 두 번째 채널: C 커널5(로봇/커널/안전커널5.c)가 표 대신 닫힌 식으로 같은 명령을 따로 인증해야 보낸다
# 그 밖의 센서 경계(채널·힘·끝점·타코 적분)와 래치·비상·원점·출력 규칙은 2계와 같다.
# 새 틀(틀메서드를 다시 적음)이라 판정기(조합한 클래스)는 이 내부를 고칠 수 없다 — 엔진 규칙 그대로.
"""안전틀5 — 5계 공간안전틀 (공간안전틀의 규칙 + 모델5 의 결정·구동 응답)"""
from collections import deque

import 틀
from 로봇.결과 import 계산불일치, 안전명령, 제약정지
from 로봇.커널 import 기본켜짐, 커널5
from 로봇.고차.안전틀2 import 가속안전틀
from 로봇.공간.안전틀3 import 공간안전틀, 끝허용_기본
from 로봇.오계 import 구동5
from 로봇.오계 import 모델5 as M5


class 오계안전틀(공간안전틀):
    틀메서드 = ("판정", "일괄판정", "복제", "스냅샷", "복원", "패턴")
    모델 = M5
    환경 = M5.기본환경5(6)
    끝허용 = 끝허용_기본(M5.기본환경5(6))
    # 두 번째 계산 채널: C 커널5 (표 대신 닫힌 식으로 같은 양을 계산) — 파이썬이 보내려는 명령을 C 도 따로 인증해야 보낸다
    이중채널 = 기본켜짐()
    커널 = 커널5

    def __init__(self, **주입):
        super().__init__(**주입)
        # 장치가 알려 준 v_ref 표본 (시각, 값) — 이동평균 구동기의 상태는 지난 ΣT 동안의 v_ref 로 정해진다
        self._역사 = deque(maxlen=M5.역사길이(self.환경) + 64)
        # 응답표를 미리 만든다 (칸 수 L 마다 한 번 — 판정 중에 만들면 주기 예산을 넘는다)
        for L in (2, 4, 8, 16, 32, 64):
            구동5.응답표(self.환경.주기, M5._필터(self.환경), L)

    def _표본들(self):
        return [v for _, v in self._역사]

    def _역사추가(self, m, 명령, 처음, k):
        """장치 표본을 채운다. 지난 표본 뒤 장치가 낸 표본 = 적용한 명령을 처음, …, k 번 제동한 사슬
        (같은 명령이면 처음 = 지난번 k + 1, 새 명령이면 0). 사슬이 일찍 0 에 닿았으면 그 뒤는 0 이 이어진다.
        (패킷이 끊긴 동안에도 장치는 이 사슬대로 갔다 — 2계 구동 확인이 이미 사슬을 확인했다)"""
        e = self.환경
        걸음 = 1
        if self._역사:
            걸음 = max(1, int(round((m.시각 - self._역사[-1][0]) / e.주기)))
        사슬, v = [], tuple(명령)
        for i in range(k + 1):
            if i >= 처음:
                사슬.append(v)
            v = M5.제동속도(e, v)
        if not 사슬:
            사슬 = [tuple(float(x) for x in m.실행)]
        사슬[-1] = tuple(float(x) for x in m.실행)
        if len(사슬) < 걸음:
            사슬 = 사슬 + [사슬[-1]] * (걸음 - len(사슬)) if M5.최대절대(사슬[-1]) == 0.0 else [사슬[0]] * (걸음 - len(사슬)) + 사슬
        새 = 사슬[-걸음:]
        t0 = float(m.시각) - (걸음 - 1) * e.주기
        for i, x in enumerate(새):
            self._역사.append((t0 + i * e.주기, x))
        return 걸음

    # ▶ P5 (5계) 구동 확인은 2계 그대로, 옮겨 간 양만 이동평균 구동기의 정확한 응답으로 — README「동작 순서」
    def _구동과이동(self, m):
        앞참조, 앞번호, 앞k = self._참조, self._적용번호, self._앞k
        k = 가속안전틀._구동과이동(self, m)
        명령 = next(v for b, v in reversed(self._보낸) if b == self._적용번호)
        처음 = 앞k + 1 if self._적용번호 == 앞번호 else 0
        걸음 = self._역사추가(m, 명령, 처음, k)
        이동 = M5.지난이동(self.환경, self._표본들(), 걸음)
        if 앞참조 is not None:
            self._참조 = tuple(a + b for a, b in zip(앞참조, 이동))
        self._이동 = 이동
        return k

    # ▶ P9 (5계) 결정: 제약 칸 → 모델5.결정 (5차 궤적 · 테일러 + e 사다리 칸 · 벨 점화식) — README「동작 순서」
    def _결정(self, 상태, 명령):
        e = self.환경
        s패턴, 사유 = 1.0, []
        for P in type(self)._차례["제약"]:
            t = self._부름("제약", P, 상태, 명령)
            if t < s패턴:
                s패턴 = t
            if t < 1.0:
                사유.append(P.이름)
        목표 = tuple(s패턴 * x for x in 명령)
        s, v, 표, 인증 = self.모델.결정(e, 상태.q, self._표본들(), 목표, 상태.여유, self.금지원)
        빠진 = tuple(self.모델.제약이름[i] for i, ok in enumerate(표) if not ok)
        # ▶ P9c (5계) 두 번째 채널 C 커널5 가 같은 명령을 따로 인증해야 — 못 하면 계산불일치(래치) — README「동작 순서」
        if 인증 and self.이중채널:
            c = self.커널.가능표(e, 상태.q, self._표본들(), v, 상태.여유, self.금지원)
            if c is None or not all(c[0]):
                빠진c = () if c is None else tuple(self.모델.제약이름[i] for i, ok in enumerate(c[0]) if not ok)
                raise 계산불일치("결정", "Python 명세가 인증한 5계 명령을 C 커널5 가 인증하지 못함: " + ", ".join(빠진c))
        if not 인증:
            raise 제약정지("배율", "5계 궤적(지령 + 제동 + 필터)을 인증할 수 있는 배율이 없음 — 제동: " + ", ".join(빠진), 제약들=빠진)
        if s < 1.0:
            사유.append("배율")
        return 안전명령(tuple(float(x) for x in v), s, tuple(사유))

    def 복제(self):
        새 = 가속안전틀.복제(self)
        새._역사 = deque(self._역사, maxlen=self._역사.maxlen)
        return 새

    def 스냅샷(self):
        return (가속안전틀.스냅샷(self), tuple(self._역사))

    def 복원(self, 떠둔):
        if not (isinstance(떠둔, tuple) and len(떠둔) == 2):
            return 틀.조합거부("스냅샷", "이 클래스의 스냅샷이 아님")
        r = 가속안전틀.복원(self, 떠둔[0])
        if r is None:
            self._역사 = deque(떠둔[1], maxlen=self._역사.maxlen)
        return r


# 조합5(*패턴들, **설정): 오계안전틀 위에 패턴을 묶는다
def 조합5(*패턴들, **설정):
    from 로봇.고차.안전틀2 import _실수설정
    문제 = [f"모르는 설정 {k!r}" for k in 설정 if k not in _실수설정 and k not in ("환경", "금지원", "이중채널")]
    return type("오계안전계층_" + "_".join(getattr(P, "이름", "?") for P in 패턴들), (오계안전틀,),
                {"패턴들": tuple(패턴들), "_빌더문제": tuple(문제), **{k: v for k, v in 설정.items() if k not in 문제}})
