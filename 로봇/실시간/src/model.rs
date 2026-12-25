// [초보 안내] 모델2(파이썬 명세)를 Rust 로 옮긴 것 — 같은 식, 같은 계산 순서. 실시간 감시기가 이것으로 안전 결정을 한다.
// 삼각함수를 '형식 인자' T 로 받는다: Libm(시스템 수학 → 파이썬·C 와 비트까지 같아야 함) 또는 Own(자체 구현 → 다른 채널).
// Rust 기초: trait = 여러 타입이 같은 이름의 함수를 갖게 하는 약속, impl = 그 약속을 실제로 채우기, <T: Trig> = Trig 를 지키는 어떤 타입이든.
//! 모델2 (로봇/고차/모델2.py) 의 Rust 이식 — 같은 식, 같은 연산 순서, Python min/max 의 선택 규칙.
//! 삼각함수는 형식 인자: `Libm` (시스템 libm → Python·C 와 비트 단위로 같아야 함), `Own` (자체 → 채널 B).

//! 층 (칼럼 2장): 전역 상수 = 식의 꼴(½·(j+1)·이분 32 번·1e-9 여유)과 삼각함수 · 매개변수 = Env·여유 d·v앞·명령 · 종속변수 = 상자·가능표·s·v

// trig.rs (자체 삼각함수)
use crate::trig;

// Trig: sin·cos 를 제공하는 타입의 약속
pub trait Trig {
    fn sin(x: f64) -> f64;
    fn cos(x: f64) -> f64;
}

// Libm: 시스템 수학 라이브러리를 쓰는 표시 타입
pub struct Libm;
// Own: 자체 삼각함수를 쓰는 표시 타입
pub struct Own;

// Libm 은 f64 의 기본 sin·cos
impl Trig for Libm {
    fn sin(x: f64) -> f64 {
        x.sin()
    }
    fn cos(x: f64) -> f64 {
        x.cos()
    }
}

// Own 은 trig.rs 의 sin·cos
impl Trig for Own {
    fn sin(x: f64) -> f64 {
        trig::sin(x)
    }
    fn cos(x: f64) -> f64 {
        trig::cos(x)
    }
}

// Clone(복사 가능), Debug(출력 가능) 자동 구현
#[derive(Clone, Debug)]
// Env: 환경 (모델2.환경2 와 같은 칸)
pub struct Env {
    pub h: f64,
    pub l: Vec<f64>,
    pub surf: f64,
    pub k: f64,
    pub fmax: f64,
    pub wmax: f64,
    pub vmax: f64,
    pub qlo: Vec<f64>,
    pub qhi: Vec<f64>,
    pub wlo: [f64; 2],
    pub whi: [f64; 2],
    pub e: f64,
    pub surfvar: f64,
    pub amax: f64,
    pub ab: f64,
}

// Env 의 함수들
impl Env {
    // from_array: 숫자 배열(파이썬 커널2.환경배열 과 같은 순서) → 환경. 모양이 틀리면 None
    /// 커널2.환경배열 과 같은 순서: h surf k fmax wmax vmax wlo0 wlo1 whi0 whi1 E surfvar amax ab | L | qlo | qhi
    pub fn from_array(a: &[f64]) -> Option<Env> {
        // 길이가 14 + 3n 이 아니면 None
        if a.len() < 17 || !(a.len() - 14).is_multiple_of(3) {
            return None;
        }
        // 관절 수
        let n = (a.len() - 14) / 3;
        // 관절 8 개 초과이거나 무한·nan 이 있으면 None
        if n > 8 || a.iter().any(|x| !x.is_finite()) {
            return None;
        }
        // 구조체 채우기
        Some(Env {
            h: a[0],
            surf: a[1],
            k: a[2],
            fmax: a[3],
            wmax: a[4],
            vmax: a[5],
            wlo: [a[6], a[7]],
            whi: [a[8], a[9]],
            e: a[10],
            surfvar: a[11],
            amax: a[12],
            ab: a[13],
            l: a[14..14 + n].to_vec(),
            qlo: a[14 + n..14 + 2 * n].to_vec(),
            qhi: a[14 + 2 * n..14 + 3 * n].to_vec(),
        })
    }
    // n(): 관절 수
    pub fn n(&self) -> usize {
        self.l.len()
    }
}

// Copy: 값 복사가 가벼운 타입
#[derive(Clone, Copy, Debug)]
// Circle: 금지 원
pub struct Circle {
    pub x: f64,
    pub y: f64,
    pub r: f64,
}

// pymin: 파이썬 min(a, b) 와 같은 선택 규칙 (같으면 a)
/// Python min(a, b): b < a 일 때만 b
pub fn pymin(a: f64, b: f64) -> f64 {
    if b < a {
        b
    } else {
        a
    }
}

// pymax: 파이썬 max(a, b) 와 같은 규칙
/// Python max(a, b): b > a 일 때만 b
pub fn pymax(a: f64, b: f64) -> f64 {
    if b > a {
        b
    } else {
        a
    }
}

// tip: 끝 위치 (모델2.끝위치)
pub fn tip<T: Trig>(env: &Env, q: &[f64]) -> (f64, f64) {
    // x, y, 누적 각도
    let mut x = 0.0;
    let mut y = 0.0;
    let mut th = 0.0;
    // 링크마다
    for j in 0..env.n() {
        // 누적
        th += q[j];
        // x 더하기
        x += env.l[j] * T::cos(th);
        // y 더하기
        y += env.l[j] * T::sin(th);
    }
    // (x, y)
    (x, y)
}

// slope: 1차 변화와 2차 상한 (모델2.기울기)
pub fn slope<T: Trig>(env: &Env, q: &[f64], v: &[f64]) -> (f64, f64, f64) {
    // 합들
    let (mut gx, mut gy, mut hh, mut th, mut thd) = (0.0, 0.0, 0.0, 0.0, 0.0);
    // 링크마다
    for j in 0..env.n() {
        // 누적 각도
        th += q[j];
        // 누적 각도 변화
        thd += env.h * v[j];
        // gx
        gx -= env.l[j] * T::sin(th) * thd;
        // gy
        gy += env.l[j] * T::cos(th) * thd;
        // H
        hh += env.l[j] * thd * thd;
    }
    // 결과
    (gx, gy, hh)
}

// lip: Σ L_j (j+1)
pub fn lip(env: &Env) -> f64 {
    let mut s = 0.0;
    for j in 0..env.n() {
        s += env.l[j] * (j as f64 + 1.0);
    }
    s
}

// unc: 기울기 불확실 (모델2.기울기불확실)
pub fn unc(env: &Env, v: &[f64], d: f64) -> f64 {
    let mut s = 0.0;
    // 관절 i 마다
    for i in 0..env.n() {
        // 꼬리 합
        let mut tail = 0.0;
        for j in i..env.n() {
            tail += env.l[j] * (j as f64 + 1.0);
        }
        // |Δ_i| × 꼬리
        s += (env.h * v[i]).abs() * tail;
    }
    // × δ
    s * d
}

// tipspeed: 끝 속도 상한
pub fn tipspeed(env: &Env, v: &[f64]) -> f64 {
    let mut s = 0.0;
    let mut sum = 0.0;
    for j in 0..env.n() {
        sum += v[j];
        s += env.l[j] * sum.abs();
    }
    s
}

// maxabs: 가장 큰 절댓값
pub fn maxabs(v: &[f64]) -> f64 {
    let mut m = 0.0;
    for x in v {
        if x.abs() > m {
            m = x.abs();
        }
    }
    m
}

// brake_sigma: 제동 거리 (모델2.제동시그마)
pub fn brake_sigma(env: &Env, v: &[f64]) -> f64 {
    // 멈추는 데 걸리는 주기 수
    let m = maxabs(v) / (env.ab * env.h);
    // 한 주기 안이면 0
    if m <= 1.0 {
        return 0.0;
    }
    // K
    let k = m.ceil() - 1.0;
    // 닫힌 꼴
    k - k * (k + 1.0) / (2.0 * m)
}

// brake: 한 주기 비례 제동 (모델2.제동속도)
pub fn brake(env: &Env, v: &[f64]) -> Vec<f64> {
    // 가장 큰 속도
    let m = maxabs(v);
    // 한 주기에 멈추면 모두 0
    if m <= env.ab * env.h {
        return vec![0.0; v.len()];
    }
    // 줄이는 비율
    let k = 1.0 - env.ab * env.h / m;
    // 모든 관절에 곱하기
    v.iter().map(|x| x * k).collect()
}

// ratelimit: 가속도 한계로 자르기 (모델2.율제한)
pub fn ratelimit(env: &Env, vp: &[f64], target: &[f64]) -> Vec<f64> {
    // 한 주기 최대 변화
    let a = env.amax * env.h;
    // 관절마다
    (0..vp.len())
        .map(|i| {
            // 바꾸고 싶은 양
            let mut d = target[i] - vp[i];
            // 자르기
            if d > a {
                d = a;
            }
            if d < -a {
                d = -a;
            }
            // 앞 속도 + 변화
            vp[i] + d
        })
        .collect()
}

// Box2: 상자
#[derive(Clone, Copy, Debug)]
pub struct Box2 {
    pub xlo: f64,
    pub xhi: f64,
    pub ylo: f64,
    pub yhi: f64,
}

// at(i): 0 x아래, 1 x위, 2 y아래, 3 y위
impl Box2 {
    fn at(&self, i: usize) -> f64 {
        match i {
            0 => self.xlo,
            1 => self.xhi,
            2 => self.ylo,
            _ => self.yhi,
        }
    }
}

// pathbox: 경로 상자 (모델2.경로상자)
pub fn pathbox<T: Trig>(env: &Env, q: &[f64], v: &[f64], d: f64, sig: f64) -> Box2 {
    // 끝 위치
    let (x, y) = tip::<T>(env, q);
    // 변화
    let (gx, gy, hh) = slope::<T>(env, q, v);
    // 넓힐 폭
    let e = lip(env) * (d + 2.0 * env.e);
    // 2차 항
    let half = 0.5 * sig * sig * hh;
    // 상자
    Box2 {
        xlo: pymin(x, x + sig * gx - half) - e,
        xhi: pymax(x, x + sig * gx + half) + e,
        ylo: pymin(y, y + sig * gy - half) - e,
        yhi: pymax(y, y + sig * gy + half) + e,
    }
}

// 인자가 많다는 clippy 경고를 이 함수에서만 끈다
#[allow(clippy::too_many_arguments)]
// face: 면 하나 (모델2.면가능)
pub fn face<T: Trig>(env: &Env, q: &[f64], v: &[f64], d: f64, sig: f64, coord_y: bool, lower: bool, lim: f64) -> bool {
    // 상자
    let b = pathbox::<T>(env, q, v, d, sig);
    // x 면이면 0, y 면이면 1
    let i = usize::from(coord_y);
    // 아래쪽 면이면 상자 아래 끝 ≥ 한계면 성립
    if lower {
        if b.at(2 * i) >= lim {
            return true;
        }
    // 위쪽 면이면 위 끝 ≤ 한계면 성립
    } else if b.at(2 * i + 1) <= lim {
        return true;
    }
    // 변화
    let (gx, gy, hh) = slope::<T>(env, q, v);
    // 면 좌표의 변화
    let gi = if coord_y { gy } else { gx };
    // 멀어지는 방향을 +
    let g = if lower { gi } else { -gi };
    // 오차를 뺀 멀어짐
    let spare = g - unc(env, v, d + env.e);
    // 없으면 불가
    if spare <= 0.0 {
        return false;
    }
    // H 가 0 이면 가능
    if hh <= 0.0 {
        return true;
    }
    // σ 가 범위 안이면 가능
    sig <= 2.0 * spare / hh * (1.0 - 1e-9)
}

// boxdist: 상자와 원 중심의 최소 거리 (파이썬과 같은 max 순서)
pub fn boxdist(b: &Box2, c: &Circle) -> f64 {
    let dx = pymax(pymax(b.xlo - c.x, 0.0), c.x - b.xhi);
    let dy = pymax(pymax(b.ylo - c.y, 0.0), c.y - b.yhi);
    (dx * dx + dy * dy).sqrt()
}

// circle_ok: 금지 원 밖 (모델2.원가능)
pub fn circle_ok<T: Trig>(env: &Env, q: &[f64], v: &[f64], d: f64, sig: f64, c: &Circle) -> bool {
    // 상자가 원과 떨어지면 가능
    if boxdist(&pathbox::<T>(env, q, v, d, sig), c) >= c.r {
        return true;
    }
    // 끝 위치
    let (x, y) = tip::<T>(env, q);
    // 변화
    let (gx, gy, hh) = slope::<T>(env, q, v);
    // 중심 → 끝 벡터
    let ax = x - c.x;
    let ay = y - c.y;
    // 길이
    let da = (ax * ax + ay * ay).sqrt();
    // 변화 크기
    let gn = (gx * gx + gy * gy).sqrt();
    // 시작 불확실
    let e = lip(env) * (d + env.e);
    // 변화 불확실
    let gv = 2.0_f64.sqrt() * unc(env, v, d + env.e);
    // 오차를 뺀 멀어짐
    let spare = ax * gx + ay * gy - da * gv - e * gn - e * gv;
    // 없으면 불가
    if spare <= 0.0 {
        return false;
    }
    // 2차 항 계수
    let curv = (da + e) * 2.0_f64.sqrt() * hh;
    // 0 이면 가능
    if curv <= 0.0 {
        return true;
    }
    // 범위 안이면 가능
    sig <= 2.0 * spare / curv * (1.0 - 1e-9)
}

// joint_ok: 관절 한계 (모델2.관절가능)
pub fn joint_ok(env: &Env, q: &[f64], v: &[f64], d: f64, sig: f64) -> bool {
    // 여유 δ + 2E
    let dd = d + 2.0 * env.e;
    // 관절마다
    for i in 0..env.n() {
        // 경로 끝 각도
        let new = q[i] + sig * env.h * v[i];
        // 하한 초과량 (지금, 경로 끝)
        let lo0 = env.qlo[i] - (q[i] - dd);
        let lo = env.qlo[i] - (new - dd);
        // 나빠지면 불가
        if !(lo <= pymax(0.0, lo0) + 1e-12) {
            return false;
        }
        // 상한 초과량
        let hi0 = (q[i] + dd) - env.qhi[i];
        let hi = (new + dd) - env.qhi[i];
        // 나빠지면 불가
        if !(hi <= pymax(0.0, hi0) + 1e-12) {
            return false;
        }
    }
    // 가능
    true
}

// Table: 가능표 6 칸
pub type Table = [bool; 6];

// table: 가능표 (모델2.가능표)
pub fn table<T: Trig>(env: &Env, q: &[f64], v: &[f64], d: f64, circles: &[Circle]) -> Table {
    // 경로 길이 = 1 + 제동 거리
    let sig = 1.0 + brake_sigma(env, v);
    // 힘 한계 높이
    let flim = env.surf + env.surfvar - env.fmax / env.k;
    // 작업 공간 네 면
    let work = face::<T>(env, q, v, d, sig, false, true, env.wlo[0])
        && face::<T>(env, q, v, d, sig, false, false, env.whi[0])
        && face::<T>(env, q, v, d, sig, true, true, env.wlo[1])
        && face::<T>(env, q, v, d, sig, true, false, env.whi[1]);
    // 금지 원
    let mut circ = true;
    // 원마다
    for c in circles {
        // 하나라도 불가면
        if !circle_ok::<T>(env, q, v, d, sig, c) {
            circ = false;
        }
    }
    // 6 칸: 관절 속도, 끝 속도, 관절 한계, 작업 공간, 힘, 원
    [
        maxabs(v) <= env.wmax,
        tipspeed(env, v) <= env.vmax,
        joint_ok(env, q, v, d, sig),
        work,
        face::<T>(env, q, v, d, sig, true, true, flim),
        circ,
    ]
}

// all: 모두 참인가
pub fn all(t: &Table) -> bool {
    t.iter().all(|x| *x)
}

// mix: 섞기 a + s(b − a)
pub fn mix(a: &[f64], b: &[f64], s: f64) -> Vec<f64> {
    a.iter().zip(b).map(|(x, y)| x + s * (y - x)).collect()
}

// Decision: 결정 결과 (배율, 실행 속도, 가능표, 인증)
pub struct Decision {
    pub s: f64,
    pub v: Vec<f64>,
    pub table: Table,
    pub ok: bool,
}

// decide: 결정 (모델2.결정)
pub fn decide<T: Trig>(env: &Env, q: &[f64], vp: &[f64], cmd: &[f64], d: f64, circles: &[Circle]) -> Decision {
    // 제동 속도
    let br = brake(env, vp);
    // 원하는 속도
    let rl = ratelimit(env, vp, cmd);
    // 원하는 속도의 가능표
    let t1 = table::<T>(env, q, &rl, d, circles);
    // 모두 참이면 그대로
    if all(&t1) {
        return Decision { s: 1.0, v: rl, table: t1, ok: true };
    }
    // 이분법 범위
    let (mut lo, mut hi) = (0.0, 1.0);
    // 32 번
    for _ in 0..32 {
        // 가운데
        let mid = 0.5 * (lo + hi);
        // 섞은 속도가 모두 가능하면
        if all(&table::<T>(env, q, &mix(&br, &rl, mid), d, circles)) {
            // 아래를 올리고
            lo = mid;
        } else {
            // 아니면 위를 내린다
            hi = mid;
        }
    }
    // 찾은 비율로 섞기
    let v = mix(&br, &rl, lo);
    // 가능표
    let t = table::<T>(env, q, &v, d, circles);
    // 결과
    Decision { s: lo, ok: all(&t), v, table: t }
}

// ik: 원하는 끝 속도 → 관절 속도 (감쇠 최소제곱)
/// 감쇠 최소제곱 역기구학 (끝비례제어 의 명령)
pub fn ik<T: Trig>(env: &Env, q: &[f64], tv: (f64, f64)) -> Vec<f64> {
    // 관절 수
    let n = env.n();
    // 감쇠
    let damp = 0.02;
    // 누적 각도
    let mut th = 0.0;
    // 누적 각도 목록
    let mut ths = Vec::with_capacity(n);
    // 관절마다
    for j in 0..n {
        th += q[j];
        ths.push(th);
    }
    // 야코비 x 행 (왼쪽부터 차례로 합 — 파이썬과 비트까지 같게)
    let jx: Vec<f64> = (0..n)
        .map(|i| {
            let mut s = 0.0;
            for j in i..n {
                s += env.l[j] * T::sin(ths[j]);
            }
            -s
        })
        .collect();
    // 야코비 y 행
    let jy: Vec<f64> = (0..n)
        .map(|i| {
            let mut s = 0.0;
            for j in i..n {
                s += env.l[j] * T::cos(ths[j]);
            }
            s
        })
        .collect();
    // JJᵀ + λ²I 의 원소들
    let mut a = 0.0;
    let mut b = 0.0;
    let mut dd = 0.0;
    // 관절마다
    for i in 0..n {
        a += jx[i] * jx[i];
        b += jx[i] * jy[i];
        dd += jy[i] * jy[i];
    }
    // 감쇠 더하기
    a += damp * damp;
    dd += damp * damp;
    // 행렬식
    let det = a * dd - b * b;
    // 역행렬 × 끝 속도
    let u = (dd * tv.0 - b * tv.1) / det;
    let w = (-b * tv.0 + a * tv.1) / det;
    // Jᵀ (u, w)
    (0..n).map(|i| jx[i] * u + jy[i] * w).collect()
}

// 아래는 단위 시험
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    // 환경 배열 모양 검사가 맞는지
    fn 환경_형식() {
        assert!(Env::from_array(&[0.0; 16]).is_none());
        assert!(Env::from_array(&[0.0; 18]).is_none());
        let mut a = vec![0.01; 17];
        a[3] = f64::NAN;
        assert!(Env::from_array(&a).is_none());
        assert!(Env::from_array(&vec![0.01; 14 + 3 * 9]).is_none());
        assert!(Env::from_array(&vec![0.01; 14 + 3 * 8]).is_some(), "관절 8 개까지 (C 커널 MAXJ)");
        assert!(Env::from_array(&[0.01; 17]).is_some());
    }
}

// true_force: 표면 아래 깊이 × 강성 (시험·시뮬용)
pub fn true_force<T: Trig>(env: &Env, q: &[f64], surf: f64) -> f64 {
    env.k * pymax(0.0, surf - tip::<T>(env, q).1)
}
