// [초보 안내] 실시간 감시기의 판정 틀 — 파이썬 안전틀2 의 한 주기 판정(_한주기)을 Rust 로 그대로 옮긴 것.
// 같은 패킷을 넣으면 파이썬과 주기마다 결과(종류·항목·속도)가 비트 단위로 같아야 한다 (로봇_실시간_틀비교.py 가 확인).
// Rust 기초: struct = 묶음 자료형, enum = 여러 경우 중 하나, impl = 그 타입의 함수들, &self = 자신을 빌려 읽기, &mut self = 자신을 바꾸며 쓰기,
// Option<T> = 값이 있거나(Some) 없음(None), Vec<T> = 길이가 바뀌는 배열, match = 경우 나누기.
//! 안전틀2 (로봇/고차/안전틀2.py 가속안전틀._한주기) 의 Rust 이식 — 같은 검사, 같은 순서, 같은 결과 (유형·항목·속도·번호).
//! 로봇_실시간_틀비교.py 가 파이썬 틀과 같은 패킷 열을 넣어 주기마다 비트 단위로 비교한다.
//!
//! 판정 흐름 (파이썬과 같음)
//!   비상 · 래치 · 원점 → 검문(시각·각도·타코·실행·힘·끝·적용·단조·간격) → 구동과 이동(적용 명령의 제동 사슬, 명령 적분 참조)
//!   → 목표 → 상태(채널·값튐·누적·힘·끝·타코 적분·재원점·명령 적분) → 초기화 또는 (제어 → 패턴 배율 → 두 채널 결정)

//!
//! 칼럼 2장의 세 층
//!   전역 상수  판정의 틀: 검사 순서·래치 규칙·관 반지름 δ+2E 의 2·이중 채널 허용 1e-12·구동 허용 1e-12 (아래 const 가 아닌 식 안의 수)
//!   매개변수   Config (env·이득·접촉·금지원·끝허용·힘잔차허용·누적잔차한계) 와 아래 pub const 기본 설정값 — 판정 중 바뀌지 않음
//!   종속변수   주기마다 계산: q·δ·참조(ref_q)·결과(Res)·육하(Detail) — 매개변수로 되돌아가지 않음

// 모델(결정·기구학), 원, 환경, 두 삼각함수 채널
use crate::model::{self, Circle, Env, Libm, Own};
// [초보 안내] 공간(3차원) 모델 — Config.space 가 있으면 기하 계산은 전부 이쪽으로 간다
use crate::model3::{self, Env3, Sphere};

// 아래 상수들은 파이썬 가속안전틀의 기본 설정값과 같다 (이름만 영어)
// 가속안전틀 기본 설정 (안전틀2.py 와 같은 값)
// 두 엔코더 채널 차 허용
pub const CHANNEL_TOL: f64 = 0.003;
// 엔코더 잡음 상한
pub const NOISE_LIMIT: f64 = 5e-4;
// 관절각 불확실 δ
pub const MEAS_MARGIN: f64 = 0.0025;
// 힘 잔차 허용
pub const FORCE_RESID: f64 = 4.0;
// 값튐 한계
pub const JUMP_TOL: f64 = 0.02;
// 누적 잔차 한계
pub const CUM_LIMIT: f64 = 0.03;
// 누적 감쇠
pub const CUM_DECAY: f64 = 0.9;
// 패킷 간격 하한·상한 (× 주기)
pub const MIN_GAP: f64 = 0.5;
pub const MAX_GAP: f64 = 2.5;
// 원점 오차
pub const HOME_MARGIN: f64 = 0.001;
// 타코 편향 한계
pub const BIAS_LIMIT: f64 = 2e-4;
// 타코 양자화
pub const TACH_QUANT: f64 = 1e-5;
// 타코 적분 폭 최대
pub const MAX_WIDTH: f64 = 0.03;
// 제어 명령 크기 상한
pub const MAX_CONTROL: f64 = 100.0;

// Config: 판정기 설정 (환경, 환경 배열, 제어 이득, 접촉감속 패턴 여부, 금지원, 끝 허용, 힘 잔차 허용, 누적 한계)
#[derive(Clone)]
pub struct Config {
    pub env: Env,
    pub envv: Vec<f64>,
    pub gain: f64,       // 끝비례제어.이득
    pub contact: bool,   // 접촉감속2 패턴
    pub circles: Vec<Circle>,
    pub tip_tol: f64,    // 끝허용
    pub force_resid: f64, // 힘잔차허용 (기본 FORCE_RESID — 강성·립에 맞춰 키울 수 있음)
    pub cum_limit: f64,   // 누적잔차한계 (기본 CUM_LIMIT)
    // [초보 안내] 공간 팔이면 Some — 그때 env 는 관절 공간 칸(주기·한계·제동)만 쓰이고 기하는 space 가 맡는다
    pub space: Option<Space3>,
}

// Space3: 공간 팔 설정 (공간 환경, 그 배열 = C 커널3 입력, 금지구들)
#[derive(Clone)]
pub struct Space3 {
    pub env: Env3,
    pub envv: Vec<f64>,
    pub spheres: Vec<Sphere>,
}

impl Space3 {
    // 배열에서 만들기 (16 + 10n 칸이 아니면 None)
    pub fn from_array(envv: &[f64], spheres: Vec<Sphere>) -> Option<Space3> {
        Some(Space3 { env: Env3::from_array(envv)?, envv: envv.to_vec(), spheres })
    }
}

// [초보 안내] 기하 계산 갈림길 — 평면이면 model, 공간이면 model3 를 부른다 (판정 흐름은 하나로 같다)
impl Config {
    // 끝 좌표 수 (평면 2, 공간 3)
    pub fn dim(&self) -> usize {
        if self.space.is_some() { 3 } else { 2 }
    }
    // 참 접촉 힘 (표면 높이 surf 일 때)
    pub fn force(&self, q: &[f64], surf: f64) -> f64 {
        match &self.space {
            Some(sp) => model3::true_force::<Libm>(&sp.env, q, surf),
            None => model::true_force::<Libm>(&self.env, q, surf),
        }
    }
    // 끝 위치 (좌표 dim 개)
    pub fn tip(&self, q: &[f64]) -> Vec<f64> {
        match &self.space {
            Some(sp) => model3::tip::<Libm>(&sp.env, q).to_vec(),
            None => {
                let (x, y) = model::tip::<Libm>(&self.env, q);
                vec![x, y]
            }
        }
    }
    // 역기구학 (끝 속도 tv → 관절 속도)
    pub fn ik(&self, q: &[f64], tv: &[f64]) -> Vec<f64> {
        match &self.space {
            Some(sp) => model3::ik::<Libm>(&sp.env, q, tv),
            None => model::ik::<Libm>(&self.env, q, (tv[0], tv[1])),
        }
    }
}

// Pkt: 센서 패킷 하나 (시각, 엔코더 A·B, 힘, 타코, 장치 설정 속도, 끝점 추적기, 적용 명령 번호)
pub struct Pkt {
    pub t: f64,
    pub qa: Vec<f64>,
    pub qb: Vec<f64>,
    pub f: f64,
    pub tach: Vec<f64>,
    pub exec: Vec<f64>,
    pub tip: Option<Vec<f64>>, // 끝점 추적기 (좌표 dim 개)
    pub applied: Option<u64>,
}

// Res: 결과 — Cmd(안전명령: 속도, 배율) 또는 Err(실패: 종류, 항목 — 파이썬 클래스 이름 그대로)
/// 결과: 안전명령(속도, 배율) 또는 판정예외(유형, 항목) — 파이썬 클래스 이름과 항목을 그대로 쓴다
#[derive(Clone, Debug, PartialEq)]
pub enum Res {
    Cmd { v: Vec<f64>, s: f64 },
    Err { kind: &'static str, item: &'static str },
}

// Prev: 앞 주기 정보 (시각, 관절각, 누적 잔차)
#[derive(Clone)]
pub(crate) struct Prev {
    t: f64,
    q: Vec<f64>,
    cum: Vec<f64>,
}

// Origin: 원점 (자세, 타코, 시각)
#[derive(Clone)]
pub struct Origin {
    pub q: Vec<f64>,
    pub tach: Vec<f64>,
    pub t: f64,
}

// Frame: 판정기 상태 전체
#[derive(Clone)]
pub struct Frame {
    // 설정
    pub cfg: Config,
    // 원점
    pub origin: Option<Origin>,
    // 재원점 필요
    pub need_origin: bool,
    // 래치 (종류, 항목)
    pub latch: Option<(&'static str, &'static str)>,
    // 비상정지 중
    pub emergency: bool,
    // 앞 주기
    pub(crate) prev: Option<Prev>,
    // 명령 적분 참조 위치
    pub ref_q: Option<Vec<f64>>,
    // 지난번까지 센 제동 횟수
    prev_k: i64,
    // 장치가 적용한 명령 번호
    applied_id: u64,
    // 마지막으로 낸 명령 번호
    pub last_id: u64,
    // 최근 보낸 명령 64 개 (번호, 속도)
    pub(crate) sent: std::collections::VecDeque<(u64, Vec<f64>)>,
    // 마지막으로 받아들인 패킷 시각
    last_t: Option<f64>,
    // 두 채널 불일치 횟수
    pub mismatch: u64,
    // [초보 안내] 5계 층이면 Some — 지난이동(이동평균 구동기의 정확한 응답)과 두 채널 결정(C 커널5 · Rust rt_check5)을 쓴다
    pub five: Option<crate::five::Five>,
    pub detail: Option<Detail>, // 마지막 래치의 육하 (누가·무엇을·언제·어디서·얼마나·왜) — 칼럼 6장 국소화
}

// Detail: 래치 육하 정보 (누가, 무엇을, 언제, 어디서=관절, 얼마나=값, 한계, 왜)
#[derive(Clone, Debug, PartialEq)]
pub struct Detail {
    pub who: &'static str,
    pub what: &'static str,
    pub when: f64,
    pub joint: usize,  // 어디서: 몫이 가장 큰 관절
    pub value: f64,    // 얼마나: 그 관절의 어긋남
    pub limit: f64,
    pub why: &'static str,
}

// argmax: 가장 큰 값의 자리 (같으면 앞자리)
/// 몫이 가장 큰 자리 (같으면 앞자리 — 파이썬 max(range, key) 와 같음)
fn argmax(xs: &[f64]) -> usize {
    let mut k = 0;
    for i in 1..xs.len() {
        if xs[i] > xs[k] {
            k = i;
        }
    }
    k
}

// detail: 육하 정보 만들기
fn detail(who: &'static str, what: &'static str, when: f64, diffs: &[f64], limit: f64, why: &'static str) -> Detail {
    let k = argmax(diffs);
    Detail { who, what, when, joint: k, value: diffs[k], limit, why }
}

// finite_vec: 길이가 n 이고 모두 유한한가
fn finite_vec(v: &[f64], n: usize) -> bool {
    v.len() == n && v.iter().all(|x| x.is_finite())
}

// err: 실패 결과 만들기
fn err(kind: &'static str, item: &'static str) -> Res {
    Res::Err { kind, item }
}

// latching: 래치하는 실패 종류인가 (센서고장·적분불일치·계산불일치)
/// 래치하는 유형 (파이썬: 센서고장 과 그 하위 적분불일치, 계산불일치)
fn latching(kind: &str) -> bool {
    matches!(kind, "센서고장" | "적분불일치" | "계산불일치")
}

// Frame 의 함수들
impl Frame {
    // new: 새 판정기 (처음 보낸 명령 = 번호 0, 속도 0)
    pub fn new(cfg: Config) -> Frame {
        let n = cfg.env.n();
        Frame {
            cfg,
            origin: None,
            need_origin: false,
            latch: None,
            emergency: false,
            prev: None,
            ref_q: None,
            prev_k: 0,
            applied_id: 0,
            last_id: 0,
            sent: std::collections::VecDeque::from(vec![(0u64, vec![0.0; n])]),
            last_t: None,
            mismatch: 0,
            five: None,
            detail: None,
        }
    }

    // ev_origin: 원점 사건 — 원점 기록, 이전·참조 지우기
    pub fn ev_origin(&mut self, o: Origin) {
        self.origin = Some(o);
        self.need_origin = false;
        self.prev = None;
        self.ref_q = None;
    }

    // ev_release: 해제 사건 — 비상·래치·이전·참조 지우기
    pub fn ev_release(&mut self) {
        self.emergency = false;
        self.latch = None;
        self.prev = None;
        self.ref_q = None;
    }

    // ev_estop: 비상정지 사건
    pub fn ev_estop(&mut self) {
        self.emergency = true;
    }

    // step: 한 주기 판정 (파이썬 _한주기)
    /// 한 주기. id = 이번에 속도 명령을 내면 붙일 번호 (HIL 은 패킷 seq, 비교 시험은 1, 2, 3, …)
    pub fn step(&mut self, p: &Pkt, target: Option<&[f64]>, id: u64) -> Res {
        // 비상정지 중이면
        if self.emergency {
            // 비상정지 결과
            return err("비상정지", "비상");
        }
        // 래치돼 있으면
        if let Some((k, i)) = self.latch {
            // 같은 실패 계속
            return err(k, i);
        }
        // 원점이 없거나 재원점 필요면
        if self.origin.is_none() || self.need_origin {
            // 재원점필요
            return err("재원점필요", "원점");
        }
        // 육하 정보 초기화
        self.detail = None; // 이번 주기에 새로 래치할 때만 육하가 생긴다
        // 실제 판정
        let r = self.inner(p, target);
        // 실패면
        if let Res::Err { kind, item } = &r {
            // 래치 종류면
            if latching(kind) {
                // 래치
                self.latch = Some((kind, item));
            }
        }
        // 결과에 따라
        match &r {
            // 안전명령이면
            Res::Cmd { v, .. } => {
                // 번호 기록
                self.last_id = id;
                // 보낸 명령 기록
                self.sent.push_back((id, v.clone()));
                // 64 개 넘으면 오래된 것 버림
                if self.sent.len() > 64 {
                    self.sent.pop_front();
                }
            }
            // 실패면 이전 지우기
            Res::Err { .. } => self.prev = None,
        }
        // 결과
        r
    }

    // inner: 실제 판정 (파이썬 _입구 → _구동과이동 → _상태 → _결정 순서 그대로)
    fn inner(&mut self, p: &Pkt, target: Option<&[f64]>) -> Res {
        // 환경 복사
        let env = self.cfg.env.clone();
        // 관절 수
        let n = env.n();
        // ── 검문 ──
        // 시각이 유한한가
        if !p.t.is_finite() {
            return err("시각거부", "시각");
        }
        // 엔코더 A·B
        for (nm, q) in [("qa", &p.qa), ("qb", &p.qb)] {
            // n 개 유한한가
            if !finite_vec(q, n) {
                return err("센서거부", nm);
            }
            // 기구적으로 가능한 각도인가
            if q.iter().zip(env.qlo.iter().zip(&env.qhi)).any(|(x, (lo, hi))| !(lo - 0.5 <= *x && *x <= hi + 0.5)) {
                return err("센서거부", nm);
            }
        }
        // 타코
        if !finite_vec(&p.tach, n) {
            return err("센서거부", "타코");
        }
        // 장치 설정 속도
        if !(finite_vec(&p.exec, n) && model::maxabs(&p.exec) <= env.wmax) {
            return err("센서거부", "실행");
        }
        // 힘
        if !(p.f.is_finite() && -1.0 <= p.f && p.f <= 10.0 * env.fmax) {
            return err("센서거부", "힘");
        }
        // 끝점 추적기
        if let Some(t) = &p.tip {
            // 좌표 수가 맞고 유한하고 |좌표| ≤ 2 여야 한다
            if !(finite_vec(t, self.cfg.dim()) && model::maxabs(t) <= 2.0) {
                return err("센서거부", "끝");
            }
        }
        // 받아들인 마지막 패킷보다 늦은가 (재생 막기)
        if let Some(lt) = self.last_t {
            if !(p.t > lt) {
                return err("시각거부", "시각");
            }
        }
        // 적용 번호가 뒤로 가면 오래된 패킷
        if let Some(a) = p.applied {
            if a < self.applied_id {
                return err("센서거부", "적용");
            }
        }
        // 마지막 시각 갱신
        self.last_t = Some(p.t);
        // 앞 주기가 있으면 간격 검사
        if let Some(pr) = &self.prev {
            let dt = p.t - pr.t;
            if !(MIN_GAP * env.h <= dt && dt <= MAX_GAP * env.h) {
                return err("시각거부", "시각");
            }
        }
        // ── 구동과 이동 ──
        // 장치가 적용했다는 명령 번호 (없으면 마지막 번호)
        let id = p.applied.unwrap_or(self.last_id);
        // 그 번호의 명령을 찾는다 (없으면 센서고장 구동)
        let cmd = match self.sent.iter().rev().find(|(b, _)| *b == id) {
            Some((_, c)) => c.clone(),
            None => return err("센서고장", "구동"),
        };
        // 그 명령에서 시작해
        let mut v = cmd.clone();
        // 몇 번 제동한 값인지
        let mut k: Option<i64> = None;
        // 최대 10000 번
        for i in 0..=10_000i64 {
            // 보고 값과 같으면
            if p.exec.iter().zip(&v).all(|(a, b)| (a - b).abs() <= 1e-12 * b.abs().max(1.0)) {
                // k 번
                k = Some(i);
                break;
            }
            // 0 이면 멈춤
            if model::maxabs(&v) == 0.0 {
                break;
            }
            // 한 번 더 제동
            v = model::brake(&env, &v);
        }
        // 사슬에 없으면 센서고장 구동
        let Some(k) = k else { return err("센서고장", "구동") };
        // 같은 명령이면 지난번 다음 단계부터 이동을 센다
        let first = if id == self.applied_id { self.prev_k + 1 } else { 0 };
        // 이동량
        let mut disp = vec![0.0; n];
        // 명령부터
        let mut v = cmd.clone();
        // 0..k 단계
        for i in 0..=k {
            // 새로 센 단계면
            if i >= first {
                // 한 주기 이동 더하기
                for j in 0..n {
                    disp[j] += env.h * v[j];
                }
            }
            // 다음 제동 단계
            v = model::brake(&env, &v);
        }
        // 5계: 장치 표본 역사를 채우고, 옮겨 간 양은 이동평균 구동기의 정확한 응답으로 (파이썬 안전틀5 P5)
        if let Some(f5) = self.five.as_mut() {
            disp = f5.record(p.t, &cmd, first, k, &p.exec);
        }
        // 기억
        self.applied_id = id;
        self.prev_k = k;
        // 명령 적분 참조
        match &mut self.ref_q {
            // 없으면 지금 측정으로 닻
            None => self.ref_q = Some(p.qa.iter().zip(&p.qb).map(|(a, b)| (a + b) / 2.0).collect()),
            // 있으면 이동을 더한다
            Some(r) => {
                for j in 0..n {
                    r[j] += disp[j];
                }
            }
        }
        // ── 목표 ──
        // 목표 검사
        if let Some(tg) = target {
            // 좌표 수가 맞고 유한하고 |좌표| ≤ 10
            if !(finite_vec(tg, self.cfg.dim()) && model::maxabs(tg) <= 10.0) {
                return err("목표거부", "목표");
            }
        }
        // ── 상태 ──
        // 두 엔코더 차
        let dq: Vec<f64> = p.qa.iter().zip(&p.qb).map(|(a, b)| (a - b).abs()).collect();
        // 채널 허용을 넘으면
        if dq.iter().copied().fold(0.0, model::pymax) > CHANNEL_TOL {
            // 육하 기록
            self.detail = Some(detail("엔코더 A·B", "채널", p.t, &dq, CHANNEL_TOL, "|qa − qb| > 채널허용"));
            // 센서고장 채널
            return err("센서고장", "채널");
        }
        // 두 채널 평균 = 관절각
        let q: Vec<f64> = p.qa.iter().zip(&p.qb).map(|(a, b)| (a + b) / 2.0).collect();
        // 누적 잔차
        let mut cum = vec![0.0; n];
        // 앞 주기가 있으면
        if let Some(pr) = &self.prev {
            // 예측 = 앞 각도 + 이동
            let pred: Vec<f64> = (0..n).map(|j| pr.q[j] + disp[j]).collect();
            // 예측과의 차
            let dj: Vec<f64> = q.iter().zip(&pred).map(|(a, b)| (a - b).abs()).collect();
            // 값튐 한계를 넘으면
            if dj.iter().copied().fold(0.0, model::pymax) > JUMP_TOL {
                self.detail = Some(detail("엔코더", "값튐", p.t, &dj, JUMP_TOL, "|측정 − 예측| > 값튐한계"));
                // 센서고장 값튐
                return err("센서고장", "값튐");
            }
            // 누적 잔차
            cum = (0..n).map(|i| CUM_DECAY * pr.cum[i] + (q[i] - pred[i])).collect();
            // 누적 한계를 넘으면
            if model::maxabs(&cum) > self.cfg.cum_limit {
                let dc: Vec<f64> = cum.iter().map(|x| x.abs()).collect();
                self.detail = Some(detail("엔코더 또는 구동기", "누적잔차", p.t, &dc, self.cfg.cum_limit, "감쇠 누적 잔차 > 한계"));
                // 센서고장 누적잔차
                return err("센서고장", "누적잔차");
            }
        }
        // 표면이 낮을 때 모델 힘
        let lo = self.cfg.force(&q, env.surf);
        // 높을 때 모델 힘
        let hi = self.cfg.force(&q, env.surf + env.surfvar);
        // 측정 힘이 구간에서 너무 벗어나면
        if model::pymax(lo - p.f, p.f - hi) > self.cfg.force_resid {
            self.detail = Some(detail("힘 센서", "힘", p.t, &[model::pymax(lo - p.f, p.f - hi)], self.cfg.force_resid, "모델 힘 구간 밖"));
            // 센서고장 힘
            return err("센서고장", "힘");
        }
        // 끝점 추적기가 있으면
        if let Some(t) = &p.tip {
            // 기구학 끝과 좌표마다의 차
            let dt: Vec<f64> = self.cfg.tip(&q).iter().zip(t).map(|(a, b)| (a - b).abs()).collect();
            // 추적기와 크게 다르면
            if dt.iter().copied().fold(0.0, model::pymax) > self.cfg.tip_tol {
                self.detail = Some(detail("끝점 추적기 / 엔코더", "끝", p.t, &dt, self.cfg.tip_tol, "|기구학 끝 − 추적기 끝| > 끝허용"));
                // 센서고장 끝
                return err("센서고장", "끝");
            }
        }
        // 원점
        let o = self.origin.clone().expect("원점");
        // 타코 적분 위치
        let integ: Vec<f64> = (0..n).map(|i| o.q[i] + (p.tach[i] - o.tach[i])).collect();
        // 적분 오차 폭
        let dint = HOME_MARGIN + BIAS_LIMIT * model::pymax(0.0, p.t - o.t) + 2.0 * TACH_QUANT;
        // 엔코더와 적분의 차
        let di: Vec<f64> = q.iter().zip(&integ).map(|(a, b)| (a - b).abs()).collect();
        // 최대
        let diff = di.iter().copied().fold(0.0, model::pymax);
        // 두 구간이 겹치지 않으면
        if diff > MEAS_MARGIN + dint {
            self.detail = Some(detail("엔코더 / 타코", "적분", p.t, &di, MEAS_MARGIN + dint, "두 구간이 서로소"));
            // 적분불일치
            return err("적분불일치", "적분");
        }
        // 적분 폭이 너무 크면
        if dint > MAX_WIDTH {
            // 재원점 필요
            self.need_origin = true;
            return err("재원점필요", "적분폭");
        }
        // 유효 δ
        let mut delta = model::pymax(MEAS_MARGIN, diff + dint);
        // 참조 허용
        let dref = NOISE_LIMIT + 2.0 * env.e;
        // 참조 위치
        let rq = self.ref_q.as_ref().expect("참조");
        // 측정과 참조의 차
        let dr: Vec<f64> = q.iter().zip(rq).map(|(a, b)| (a - b).abs()).collect();
        // 최대
        let diff_ref = dr.iter().copied().fold(0.0, model::pymax);
        // 너무 다르면
        if diff_ref > dref + NOISE_LIMIT {
            self.detail = Some(detail("엔코더 또는 구동기", "명령적분", p.t, &dr, dref + NOISE_LIMIT, "|q − 명령 적분 참조| > 한계"));
            // 센서고장 명령적분
            return err("센서고장", "명령적분");
        }
        // δ 를 참조까지 덮게
        delta = model::pymax(delta, diff_ref + dref);
        // ── 결정 ──
        // 첫 주기면
        if self.prev.is_none() {
            // 제동 속도로 초기화
            let v = model::brake(&env, &p.exec);
            // 이번 주기 기억
            self.prev = Some(Prev { t: p.t, q, cum });
            // 안전명령 (배율 0)
            return Res::Cmd { v, s: 0.0 };
        }
        // 제어 명령: 목표가 없으면 0
        let cmd = match target {
            None => vec![0.0; n],
            // 있으면 끝비례제어 (역기구학)
            Some(tg) => {
                // 끝 오차 × 이득 = 바라는 끝 속도
                let tv: Vec<f64> = self.cfg.tip(&q).iter().zip(tg).map(|(a, b)| self.cfg.gain * (b - a)).collect();
                self.cfg.ik(&q, &tv)
            }
        };
        // 계약 (안전틀2 계약2.제어): 유한하고 최대제어(100) 이하 — 아니면 칸오류 (래치 아님)
        // 계약: 유한하고 최대 제어 이하 (아니면 칸오류, 래치 아님)
        if !(finite_vec(&cmd, n) && model::maxabs(&cmd) <= MAX_CONTROL) {
            return err("칸오류", "제어");
        }
        // 접촉감속 패턴: 표면에 닿아 있으면 절반
        let scale = if self.cfg.contact && self.cfg.force(&q, env.surf) > 0.0 { 0.5 } else { 1.0 };
        // 명령 × 배율
        let cmd: Vec<f64> = cmd.iter().map(|x| scale * x).collect();
        // 두 채널로 결정
        // 5계면 C 커널5 · Rust rt_check5 두 채널, 아니면 2계 두 채널
        let decided = match &self.five {
            Some(f5) => crate::five::decide_both5(f5, &q, &cmd, delta, self.cfg.space.as_ref().map_or(&[][..], |sp| &sp.spheres[..])),
            None => decide_both(&self.cfg, &q, &p.exec, &cmd, delta),
        };
        match decided {
            // 두 채널이 다르면
            Err(()) => {
                // 불일치 세기
                self.mismatch += 1;
                // 계산불일치 (래치)
                err("계산불일치", "결정")
            }
            // 같으면
            Ok((s, v, ok)) => {
                // 인증 못 했으면
                if !ok {
                    // 제약정지
                    return err("제약정지", "배율");
                }
                // 이번 주기 기억
                self.prev = Some(Prev { t: p.t, q, cum });
                // 안전명령
                Res::Cmd { v, s }
            }
        }
    }
}

// C 커널2 함수 선언 (build.rs 가 링크한다)
extern "C" {
    // [초보 안내] C 커널3 — 인자 순서는 커널2 와 같고 원 대신 구 (x y z r)
    fn sk3_decide(
        envv: *const f64, n: i32, q: *const f64, vprev: *const f64, cmd: *const f64, delta: f64, sph: *const f64,
        ns: i32, s_out: *mut f64, v_out: *mut f64, flags_out: *mut i32,
    ) -> i32;
    fn sk3_table(
        envv: *const f64, n: i32, q: *const f64, vv: *const f64, delta: f64, sph: *const f64, ns: i32, flags: *mut i32,
    ) -> i32;
    fn sk2_decide(
        envv: *const f64, n: i32, q: *const f64, vprev: *const f64, cmd: *const f64, delta: f64, circ: *const f64,
        nc: i32, s_out: *mut f64, v_out: *mut f64, flags_out: *mut i32,
    ) -> i32;
    fn sk2_table(
        envv: *const f64, n: i32, q: *const f64, vv: *const f64, delta: f64, circ: *const f64, nc: i32, flags: *mut i32,
    ) -> i32;
}

// decide_both3: 공간 두 채널 결정 — A = C 커널3 (libm), B = Rust 모델3 (자체 삼각함수). 평면판과 같은 확인.
fn decide_both3(sp: &Space3, q: &[f64], vp: &[f64], cmd: &[f64], d: f64) -> Result<(f64, Vec<f64>, bool), ()> {
    // 관절 수
    let n = sp.env.n();
    // 구 배열 (없으면 0 하나 — 빈 포인터를 넘기지 않으려고)
    let mut c: Vec<f64> = sp.spheres.iter().flat_map(|s| [s.x, s.y, s.z, s.r]).collect();
    if c.is_empty() {
        c.push(0.0);
    }
    // 구 개수
    let ns = sp.spheres.len() as i32;
    let mut s = 0.0f64;
    let mut v = vec![0.0f64; n];
    let mut flags = [0i32; 6];
    // 채널 A
    let rc = unsafe {
        sk3_decide(sp.envv.as_ptr(), n as i32, q.as_ptr(), vp.as_ptr(), cmd.as_ptr(), d, c.as_ptr(), ns, &mut s,
                   v.as_mut_ptr(), flags.as_mut_ptr())
    };
    if rc < 0 {
        return Err(());
    }
    // 채널 B (시험 빌드에서는 FAULT_B = 1 이면 일부러 틀리게)
    #[allow(unused_mut)]
    let mut b = model3::decide::<Own>(&sp.env, q, vp, cmd, d, &sp.spheres);
    #[cfg(test)]
    if tests::FAULT_B.with(|f| f.get()) == 1 {
        b.s = 0.5 * b.s + 0.25;
    }
    // FAULT_B = 3 이면 채널 B 속도만 1e−9 틀리게
    #[cfg(test)]
    if tests::FAULT_B.with(|f| f.get()) == 3 {
        b.v[0] += 1e-9;
    }
    // 배율·속도가 1e−12 넘게 다르면 불일치
    if (s - b.s).abs() > 1e-12 || v.iter().zip(&b.v).any(|(x, y)| (x - y).abs() > 1e-12) {
        return Err(());
    }
    // 교차 가능표: B 가 A 의 속도로, A 가 B 의 속도로
    #[allow(unused_mut)]
    let mut tb = model3::table::<Own>(&sp.env, q, &v, d, &sp.spheres);
    // 시험 빌드에서만: FAULT_B = 2 이면 채널 B 가능표만 틀리게
    #[cfg(test)]
    if tests::FAULT_B.with(|f| f.get()) == 2 {
        tb[0] = !tb[0];
    }
    let mut fa = [0i32; 6];
    if unsafe { sk3_table(sp.envv.as_ptr(), n as i32, q.as_ptr(), b.v.as_ptr(), d, c.as_ptr(), ns, fa.as_mut_ptr()) } < 0 {
        return Err(());
    }
    if tb.iter().zip(&fa).any(|(x, y)| *x != (*y != 0)) {
        return Err(());
    }
    Ok((s, v, rc == 1 && b.ok))
}

// circ_flat: 원들을 (x, y, r) 평평한 배열로 (없으면 0 하나)
fn circ_flat(circles: &[Circle]) -> Vec<f64> {
    let v: Vec<f64> = circles.iter().flat_map(|c| [c.x, c.y, c.r]).collect();
    if v.is_empty() {
        vec![0.0]
    } else {
        v
    }
}

// decide_both: 채널 A(C 커널2, 시스템 libm)와 채널 B(Rust 모델, 자체 삼각함수)로 결정하고 서로 확인한다
/// 두 채널 결정: A = C 커널2 (libm), B = Rust 모델 (자체 삼각함수). 결정과 교차 가능표가 같아야 한다.
pub fn decide_both(cfg: &Config, q: &[f64], vp: &[f64], cmd: &[f64], d: f64) -> Result<(f64, Vec<f64>, bool), ()> {
    // 공간 팔이면 C 커널3 + Rust 모델3 두 채널로
    if let Some(sp) = &cfg.space {
        return decide_both3(sp, q, vp, cmd, d);
    }
    // 환경
    let env = &cfg.env;
    // 관절 수
    let n = env.n();
    // 원 배열
    let c = circ_flat(&cfg.circles);
    // 원 개수
    let nc = cfg.circles.len() as i32;
    // 결과 배율
    let mut s = 0.0f64;
    // 결과 속도
    let mut v = vec![0.0f64; n];
    // 결과 가능표
    let mut flags = [0i32; 6];
    // unsafe: C 함수 호출은 Rust 가 안전을 보장할 수 없어서 표시해야 한다
    let rc = unsafe {
        sk2_decide(
            cfg.envv.as_ptr(), n as i32, q.as_ptr(), vp.as_ptr(), cmd.as_ptr(), d, c.as_ptr(), nc, &mut s, v.as_mut_ptr(),
            flags.as_mut_ptr(),
        )
    };
    // C 쪽 입력 오류면 불일치로
    if rc < 0 {
        return Err(());
    }
    // 시험 빌드에서만: 채널 B 에 일부러 고장을 넣을 수 있게 (FAULT_B 값에 따라)
    #[cfg(test)]
    let b = if tests::FAULT_B.with(|f| f.get()) == 1 {
        let mut b = model::decide::<Own>(env, q, vp, cmd, d, &cfg.circles);
        b.s = 0.5 * b.s + 0.25;                                // 시험용 고장: 채널 B 결정을 틀리게
        b
    } else if tests::FAULT_B.with(|f| f.get()) == 3 {
        let mut b = model::decide::<Own>(env, q, vp, cmd, d, &cfg.circles);
        b.v[0] += 1e-9;                                        // 시험용 고장: 채널 B 속도만 틀리게
        b
    } else {
        model::decide::<Own>(env, q, vp, cmd, d, &cfg.circles)
    };
    // 제품 빌드: 채널 B = Rust 모델 + 자체 삼각함수로 결정
    #[cfg(not(test))]
    let b = model::decide::<Own>(env, q, vp, cmd, d, &cfg.circles);
    // 두 채널의 배율·속도가 1e−12 넘게 다르면 불일치
    if (s - b.s).abs() > 1e-12 || v.iter().zip(&b.v).any(|(x, y)| (x - y).abs() > 1e-12) {
        return Err(());
    }
    // 교차 확인: 채널 A 가 고른 속도를 채널 B 가능표로
    #[allow(unused_mut)]
    let mut tb = model::table::<Own>(env, q, &v, d, &cfg.circles);
    // 시험용 고장: 채널 B 가능표만 틀리게
    #[cfg(test)]
    if tests::FAULT_B.with(|f| f.get()) == 2 {
        tb[0] = !tb[0];                                        // 시험용 고장: 채널 B 가능표만 틀리게
    }
    // 채널 B 가 고른 속도를 채널 A(C) 가능표로
    let mut fa = [0i32; 6];
    if unsafe { sk2_table(cfg.envv.as_ptr(), n as i32, q.as_ptr(), b.v.as_ptr(), d, c.as_ptr(), nc, fa.as_mut_ptr()) } < 0 {
        return Err(());
    }
    // 두 가능표가 다르면 불일치
    if tb.iter().zip(&fa).any(|(x, y)| *x != (*y != 0)) {
        return Err(());
    }
    // (배율, 속도, 두 채널 모두 인증했는가)
    Ok((s, v, rc == 1 && b.ok))
}

// 아래는 단위 시험 (cargo test)
#[cfg(test)]
mod tests {
    use super::*;
    // 시험용 고장 스위치 (스레드마다 하나)
    thread_local! { pub static FAULT_B: std::cell::Cell<u8> = const { std::cell::Cell::new(0) }; }

    // cfg(): 시험용 설정 (2 관절)
    fn cfg() -> Config {
        let envv = vec![0.01, -0.25, 2000.0, 8.0, 2.0, 0.7, 0.05, -0.35, 0.7, 0.4, 0.0005, 0.004, 8.0, 5.0, 0.4, 0.3, -2.0, -2.4, 1.0, 2.4];
        Config { env: Env::from_array(&envv).unwrap(), envv, gain: 2.0, contact: false, circles: vec![], tip_tol: 0.004, force_resid: FORCE_RESID, cum_limit: CUM_LIMIT, space: None }
    }

    // pkt(): 시험용 패킷
    fn pkt(t: f64, q: &[f64]) -> Pkt {
        Pkt { t, qa: q.to_vec(), qb: q.to_vec(), f: 0.0, tach: vec![0.0; 2], exec: vec![0.0; 2], tip: None, applied: Some(0) }
    }

    #[test]
    // 채널 B 결정이 틀리면 계산불일치로 래치되고, 해제·비상정지가 제대로 동작하는가
    fn 채널_불일치는_래치() {
        let mut f = Frame::new(cfg());
        let q = [-0.6, 1.2];
        f.ev_origin(Origin { q: q.to_vec(), tach: vec![0.0; 2], t: 0.0 });
        assert!(matches!(f.step(&pkt(0.0, &q), Some(&[0.45, -0.1][..]), 1), Res::Cmd { .. }));
        let mut p = pkt(0.01, &q);
        p.applied = Some(1);
        FAULT_B.with(|x| x.set(1));
        let r = f.step(&p, Some(&[0.45, -0.1][..]), 2);
        FAULT_B.with(|x| x.set(0));
        assert_eq!(r, Res::Err { kind: "계산불일치", item: "결정" });
        assert_eq!(f.mismatch, 1);
        assert_eq!(f.step(&pkt(0.02, &q), None, 3), Res::Err { kind: "계산불일치", item: "결정" });
        f.ev_release();
        f.ev_estop();
        assert_eq!(f.step(&pkt(0.03, &q), None, 3), Res::Err { kind: "비상정지", item: "비상" });
    }

    // 공간 6축 설정 (기본환경3(6), 커널3 배열 순서)
    fn cfg3() -> Config {
        let envv = vec![0.01, -0.1, 500.0, 10.0, 1.0, 0.25, 0.05, -0.45, -0.2, 0.75, 0.45, 0.55, 0.0005, 0.004, 8.0, 5.0,
            0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0,
            1.0, 0.0, 0.0, 0.0, 0.12, 0.3, 0.0, 0.0, 0.25, 0.0, 0.0, 0.0, 0.0, -0.06, 0.06, 0.0, 0.0, 0.0, 0.0, -0.04, 0.12,
            0.3, 0.25, 0.06, 0.06, 0.04, -2.6, -2.6, -2.6, -2.6, -2.6, -2.6, 2.6, 2.6, 2.6, 2.6, 2.6, 2.6];
        let sp = Space3::from_array(&envv, vec![]).unwrap();
        Config { env: sp.env.joint_env(), envv, gain: 2.0, contact: false, circles: vec![], tip_tol: 0.02, force_resid: 20.0,
                 cum_limit: CUM_LIMIT, space: Some(sp) }
    }
    #[test]
    // 공간에서도 채널 B 가 틀리면 계산불일치로 래치 · 정상이면 안전명령 · 2 좌표 목표는 목표거부 · 2 좌표 추적기는 센서거부
    fn 공간_채널_불일치는_래치() {
        let q = [0.0, -0.4, 0.9, 0.3, 0.2, 0.1];
        let p6 = |t: f64, ap: u64| Pkt { t, qa: q.to_vec(), qb: q.to_vec(), f: 0.0, tach: vec![0.0; 6], exec: vec![0.0; 6],
                                         tip: Some(vec![0.462364092914844, 0.011126806324655278, 0.00806181083803317]), applied: Some(ap) };
        let tg = [0.5, 0.05, 0.05];
        let mut f = Frame::new(cfg3());
        f.ev_origin(Origin { q: q.to_vec(), tach: vec![0.0; 6], t: 0.0 });
        assert!(matches!(f.step(&p6(0.0, 0), Some(&tg[..]), 1), Res::Cmd { .. }));
        assert!(matches!(f.step(&p6(0.01, 1), Some(&tg[..]), 2), Res::Cmd { .. }));
        FAULT_B.with(|x| x.set(1));
        let r = f.step(&p6(0.02, 2), Some(&tg[..]), 3);
        FAULT_B.with(|x| x.set(0));
        assert_eq!(r, Res::Err { kind: "계산불일치", item: "결정" });
        // 가능표만 틀려도 계산불일치 (새 틀에서)
        let mut k = Frame::new(cfg3());
        k.ev_origin(Origin { q: q.to_vec(), tach: vec![0.0; 6], t: 0.0 });
        k.step(&p6(0.0, 0), Some(&tg[..]), 1);
        FAULT_B.with(|x| x.set(2));
        let r = k.step(&p6(0.01, 1), Some(&tg[..]), 2);
        FAULT_B.with(|x| x.set(0));
        assert_eq!(r, Res::Err { kind: "계산불일치", item: "결정" });
        // 속도만 틀려도 계산불일치 (새 틀에서)
        let mut k = Frame::new(cfg3());
        k.ev_origin(Origin { q: q.to_vec(), tach: vec![0.0; 6], t: 0.0 });
        k.step(&p6(0.0, 0), Some(&tg[..]), 1);
        FAULT_B.with(|x| x.set(3));
        let r = k.step(&p6(0.01, 1), Some(&tg[..]), 2);
        FAULT_B.with(|x| x.set(0));
        assert_eq!(r, Res::Err { kind: "계산불일치", item: "결정" });
        // 목표 좌표 수가 틀리면 목표거부 (새 틀에서)
        let mut h = Frame::new(cfg3());
        h.ev_origin(Origin { q: q.to_vec(), tach: vec![0.0; 6], t: 0.0 });
        assert_eq!(h.step(&p6(0.0, 0), Some(&[0.5, 0.0][..]), 1), Res::Err { kind: "목표거부", item: "목표" });
        let mut g = Frame::new(cfg3());
        g.ev_origin(Origin { q: q.to_vec(), tach: vec![0.0; 6], t: 0.0 });
        let mut p = p6(0.0, 0);
        p.tip = Some(vec![0.46, 0.01]);
        assert_eq!(g.step(&p, Some(&tg[..]), 1), Res::Err { kind: "센서거부", item: "끝" });
    }
    #[test]
    // 가능표만 어긋나도 래치하는가
    fn 가능표만_어긋나도_래치() {
        let mut f = Frame::new(cfg());
        let q = [-0.6, 1.2];
        f.ev_origin(Origin { q: q.to_vec(), tach: vec![0.0; 2], t: 0.0 });
        f.step(&pkt(0.0, &q), Some(&[0.45, -0.1][..]), 1);
        let mut p = pkt(0.01, &q);
        p.applied = Some(1);
        FAULT_B.with(|x| x.set(2));
        let r = f.step(&p, Some(&[0.45, -0.1][..]), 2);
        FAULT_B.with(|x| x.set(0));
        assert_eq!(r, Res::Err { kind: "계산불일치", item: "결정" });
    }

    #[test]
    // 속도만 아주 조금(1e−9) 어긋나도 래치하는가
    fn 속도만_어긋나도_래치() {
        let mut f = Frame::new(cfg());
        let q = [-0.6, 1.2];
        f.ev_origin(Origin { q: q.to_vec(), tach: vec![0.0; 2], t: 0.0 });
        f.step(&pkt(0.0, &q), Some(&[0.45, -0.1][..]), 1);
        let mut p = pkt(0.01, &q);
        p.applied = Some(1);
        FAULT_B.with(|x| x.set(3));
        let r = f.step(&p, Some(&[0.45, -0.1][..]), 2);
        FAULT_B.with(|x| x.set(0));
        assert_eq!(r, Res::Err { kind: "계산불일치", item: "결정" });
    }

    #[test]
    // 구동 허용이 큰 속도에서는 상대값으로 동작하는가
    fn 구동_허용은_큰_속도에서_상대() {
        // 설정 속도 1.5 rad/s: 허용 = 1e-12 × 1.5. 1.2e-12 차는 받아들이고 1.6e-12 차는 구동 고장
        for (d, ok) in [(1.2e-12, true), (1.6e-12, false)] {
            let mut f = Frame::new(cfg());
            let q = [-0.6, 1.2];
            f.ev_origin(Origin { q: q.to_vec(), tach: vec![0.0; 2], t: 0.0 });
            f.sent.push_back((7, vec![1.5, 0.0]));
            let mut p = pkt(0.0, &q);
            p.exec = vec![1.5 + d, 0.0];
            p.applied = Some(7);
            let r = f.step(&p, None, 8);
            assert_eq!(r != (Res::Err { kind: "센서고장", item: "구동" }), ok, "차 {}", d);
        }
    }

    #[test]
    // 보낸 명령을 정확히 64 개까지만 기억하는가
    fn 보낸_명령은_64개까지_기억() {
        let mut f = Frame::new(cfg());
        let q = [-0.6, 1.2];
        f.ev_origin(Origin { q: q.to_vec(), tach: vec![0.0; 2], t: 0.0 });
        let mut t = 0.0;
        for id in 1..=70u64 {
            let mut p = pkt(t, &q);
            p.applied = Some(id - 1);                          // 장치는 바로 앞 명령(속도 0)을 따랐다
            let r = f.step(&p, None, id);
            assert!(matches!(r, Res::Cmd { .. }), "{:?}", r);
            f.prev = None;
            t += 0.01;
        }
        assert_eq!(f.sent.len(), 64);
        assert!(f.sent.iter().any(|(id, _)| *id == 70) && !f.sent.iter().any(|(id, _)| *id == 6));
    }

    /// a − b 가 정확히 tol 인 쌍: b = tol, a = 2·tol (두 배는 정확, 스터벤즈로 빼기도 정확)
    // 정확한_쌍: a − b 가 정확히 tol 이 되는 두 수 (경계 시험용)
    fn 정확한_쌍(tol: f64) -> (f64, f64) {
        let (a, b) = (2.0 * tol, tol);
        assert_eq!(a - b, tol);
        (a, b)
    }

    #[test]
    // 문턱과 정확히 같으면 통과, 1 ulp 넘으면 거부 (파이썬의 '>' 와 같은지)
    fn 문턱과_같으면_통과_넘으면_거부() {
        // 채널: |qa − qb| = 허용 → 채널 고장 아님, 1 ulp 넘으면 채널 고장 (명세 안전틀2 는 '>' )
        let (a, b) = 정확한_쌍(CHANNEL_TOL);
        for (qa, latch) in [(a, false), (f64::from_bits(a.to_bits() + 1), true)] {
            let mut f = Frame::new(cfg());
            f.ev_origin(Origin { q: vec![b, 1.2], tach: vec![0.0; 2], t: 0.0 });
            let mut p = pkt(0.0, &[b, 1.2]);
            p.qa[0] = qa;
            let r = f.step(&p, None, 1);
            assert_eq!(r == (Res::Err { kind: "센서고장", item: "채널" }), latch, "채널 {:?}", r);
        }
        // 값튐: |q − 예측| = 값튐한계 (속도 0 이라 예측 = 앞 q)
        let (a, b) = 정확한_쌍(JUMP_TOL);
        for (q0, latch) in [(a, false), (f64::from_bits(a.to_bits() + 1), true)] {
            let mut f = Frame::new(cfg());
            f.ev_origin(Origin { q: vec![b, 1.2], tach: vec![0.0; 2], t: 0.0 });
            assert!(matches!(f.step(&pkt(0.0, &[b, 1.2]), None, 1), Res::Cmd { .. }));
            let mut p = pkt(0.01, &[q0, 1.2]);
            p.applied = Some(1);
            let r = f.step(&p, None, 2);
            assert_eq!(r == (Res::Err { kind: "센서고장", item: "값튐" }), latch, "값튐 {:?}", r);
        }
        // 힘 잔차: 접촉 없음(모델 힘 0) 에서 측정 힘 = 허용 → 힘 고장 아님
        for (force, latch) in [(FORCE_RESID, false), (f64::from_bits(FORCE_RESID.to_bits() + 1), true)] {
            let mut f = Frame::new(cfg());
            f.ev_origin(Origin { q: vec![-0.6, 1.2], tach: vec![0.0; 2], t: 0.0 });
            let mut p = pkt(0.0, &[-0.6, 1.2]);
            p.f = force;
            let r = f.step(&p, None, 1);
            assert_eq!(r == (Res::Err { kind: "센서고장", item: "힘" }), latch, "힘 {:?}", r);
        }
    }

    #[test]
    // 육하 정보의 '어디서(관절)' 와 '얼마나(값)' 가 맞는가
    fn 육하_어디서와_얼마나() {
        // 관절 1 채널만 0.01 어긋남 → 어디서 = 관절 1, 값 0.01, 한계 = 채널허용
        let mut f = Frame::new(cfg());
        f.ev_origin(Origin { q: vec![-0.6, 1.2], tach: vec![0.0; 2], t: 0.0 });
        let mut p = pkt(0.25, &[-0.6, 1.2]);
        p.qa[1] += 0.01;
        assert_eq!(f.step(&p, None, 1), Res::Err { kind: "센서고장", item: "채널" });
        let d = f.detail.clone().unwrap();
        assert_eq!((d.joint, d.what, d.when, d.limit), (1, "채널", 0.25, CHANNEL_TOL));
        assert!((d.value - 0.01).abs() < 1e-12);
        assert_eq!(argmax(&[0.1, 0.3, 0.3, 0.2]), 1, "같은 몫이면 앞자리");
        assert_eq!(argmax(&[0.5]), 0);
    }

    #[test]
    // 원점 전에는 재원점필요
    fn 원점_전() {
        let mut f = Frame::new(cfg());
        assert_eq!(f.step(&pkt(0.0, &[0.0, 0.5]), None, 1), Res::Err { kind: "재원점필요", item: "원점" });
    }
}
