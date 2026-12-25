//! [초보 안내] 5계(크래클까지) 안전 판단의 세 번째 계산 채널 — 파이썬 명세(로봇/오계/모델5.py)와
//! C 커널5(로봇/커널/안전커널5.c)와 같은 판단을 Rust 로 다시 적었다. 계산 방법은 C 와 같은 '닫힌 식':
//!
//!   v_ref(t) = Σ_j V_j · 모자(t − t_j)                       (명령 속도 표본을 선분으로 잇기)
//!   P_k(t)   = v_ref 를 k 번 적분한 것
//!   q^(m)(t) = (1/(T₁T₂T₃)) · Σ_{A ⊆ {T₁,T₂,T₃}} (−1)^{|A|} · P_{4−m}(t − ΣA)     (이동평균 세 번, m = 1..4)
//!
//! 그 위에 e 사다리 칸(4차 테일러 + 5계 나머지), i·π 회전 반경, 벨 점화식, 제약 8개.
//! 관절 번호로 도는 반복은 수식(Σ_j)을 그대로 옮긴 것이라 clippy 의 needless_range_loop 만 끈다.
//! 출처: [S57] 이동평균 구동, [S58] 벨 다항식, [S59] 테일러 나머지·e 꼬리 — 출처.md
#![allow(clippy::needless_range_loop)]

/// 최대 표본 수 (계획이 이보다 길면 입력 오류)
pub const MAX_SAMPLES: usize = 480;
/// 제약 이름 (파이썬 모델5.제약이름 과 같은 순서)
pub const CONSTRAINTS: [&str; 8] = ["관절속도", "끝속도", "관절한계", "작업공간", "접촉힘", "금지구", "힘률", "끝저크"];

/// 환경: 파이썬 커널5.환경배열 과 같은 순서의 숫자를 이름 붙여 담는다
#[derive(Clone, Debug)]
pub struct Env {
    pub n: usize,
    pub h: f64,
    pub surf: f64,
    pub k: f64,
    pub fmax: f64,
    pub vmax: f64,
    pub emax: f64,
    pub wlo: [f64; 3],
    pub whi: [f64; 3],
    pub e: f64,
    pub svar: f64,
    pub amax: f64,
    pub abrk: f64,
    pub kind: Vec<u8>,
    pub axis: Vec<[f64; 3]>,
    pub link: Vec<[f64; 3]>,
    pub len: Vec<f64>,
    pub qlo: Vec<f64>,
    pub qhi: Vec<f64>,
    /// 필터 시간 (긴 것부터)
    pub t: [f64; 3],
    pub fdot: f64,
    pub ejerk: f64,
}

impl Env {
    /// 숫자 배열(16 + 10n + 5 개)에서 읽는다. 길이·값이 이상하면 None
    pub fn from_array(a: &[f64], n: usize) -> Option<Env> {
        if n == 0 || n > 12 || a.len() != 16 + 10 * n + 5 {
            return None;
        }
        let mut it = a.iter().copied();
        let mut nx = || it.next().unwrap_or(f64::NAN);
        let (h, surf, k, fmax, vmax, emax) = (nx(), nx(), nx(), nx(), nx(), nx());
        let wlo = [nx(), nx(), nx()];
        let whi = [nx(), nx(), nx()];
        let (e, svar, amax, abrk) = (nx(), nx(), nx(), nx());
        let mut kind = Vec::with_capacity(n);
        for _ in 0..n {
            let x = nx();
            if x == 0.0 {
                kind.push(0);
            } else if x == 1.0 {
                kind.push(1);
            } else {
                return None;
            }
        }
        let axis: Vec<[f64; 3]> = (0..n).map(|_| [nx(), nx(), nx()]).collect();
        let link: Vec<[f64; 3]> = (0..n).map(|_| [nx(), nx(), nx()]).collect();
        let len: Vec<f64> = (0..n).map(|_| nx()).collect();
        let qlo: Vec<f64> = (0..n).map(|_| nx()).collect();
        let qhi: Vec<f64> = (0..n).map(|_| nx()).collect();
        let mut t = [nx(), nx(), nx()];
        t.sort_by(|x, y| y.partial_cmp(x).unwrap_or(std::cmp::Ordering::Equal));
        let (fdot, ejerk) = (nx(), nx());
        if !(h > 0.0 && t[2] > 0.0 && abrk > 0.0) {
            return None;
        }
        Some(Env { n, h, surf, k, fmax, vmax, emax, wlo, whi, e, svar, amax, abrk, kind, axis, link, len, qlo, qhi, t, fdot, ejerk })
    }

    /// 지난 표본 수 K = 2 + ⌈ΣT/h⌉
    pub fn history_len(&self) -> usize {
        2 + ((self.t[0] + self.t[1] + self.t[2]) / self.h).ceil() as usize
    }
}

/// 가장 큰 |v_i|
pub fn maxabs(v: &[f64]) -> f64 {
    v.iter().fold(0.0, |m: f64, x| m.max(x.abs()))
}

/// 제동속도: 가장 빠른 관절이 a_b·h 만큼 줄도록 같은 비율로 (한 번에 멈출 수 있으면 0)
pub fn brake(e: &Env, v: &[f64]) -> Vec<f64> {
    let m = maxabs(v);
    if m <= e.abrk * e.h {
        return vec![0.0; v.len()];
    }
    let r = 1.0 - e.abrk * e.h / m;
    v.iter().map(|x| x * r).collect()
}

/// 율제한: 한 주기 속도 변화를 ±a·h 로 자른다
pub fn ratelimit(e: &Env, v0: &[f64], cmd: &[f64]) -> Vec<f64> {
    let a = e.amax * e.h;
    v0.iter().zip(cmd).map(|(v, c)| v + (c - v).clamp(-a, a)).collect()
}

/// 직동상한 B_j = max(|하한|, |상한|) + 1
pub fn pbound(e: &Env, j: usize) -> f64 {
    e.qlo[j].abs().max(e.qhi[j].abs()) + 1.0
}

/// 립시츠 상수
pub fn lipschitz(e: &Env) -> f64 {
    let (mut s, mut c) = (0.0, 0.0);
    for j in 0..e.n {
        if e.kind[j] == 0 {
            c += 1.0;
        } else {
            s += 1.0 + pbound(e, j) * c;
        }
        s += e.len[j] * c;
    }
    s
}

/// 끝속도상한
pub fn tipspeed(e: &Env, v: &[f64]) -> f64 {
    let (mut s, mut sum) = (0.0, 0.0);
    for j in 0..e.n {
        if e.kind[j] == 0 {
            sum += v[j].abs();
        } else {
            s += v[j].abs() + pbound(e, j) * sum;
        }
        s += e.len[j] * sum;
    }
    s
}

/// 순기구학: e^{θK} = I + sinθ·K + (1 − cosθ)·K²
pub fn fk(e: &Env, q: &[f64]) -> [f64; 3] {
    let mut r = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]];
    let mut p = [0.0; 3];
    for j in 0..e.n {
        let a = e.axis[j];
        if e.kind[j] == 0 {
            let (s, c1) = (q[j].sin(), 1.0 - q[j].cos());
            let k = [[0.0, -a[2], a[1]], [a[2], 0.0, -a[0]], [-a[1], a[0], 0.0]];
            let mut g = [[0.0; 3]; 3];
            for (rr, row) in g.iter_mut().enumerate() {
                for (cc, x) in row.iter_mut().enumerate() {
                    let k2: f64 = (0..3).map(|m| k[rr][m] * k[m][cc]).sum();
                    *x = if rr == cc { 1.0 } else { 0.0 } + s * k[rr][cc] + c1 * k2;
                }
            }
            let mut nr = [[0.0; 3]; 3];
            for (rr, row) in nr.iter_mut().enumerate() {
                for (cc, x) in row.iter_mut().enumerate() {
                    *x = (0..3).map(|m| r[rr][m] * g[m][cc]).sum();
                }
            }
            r = nr;
        } else {
            for (rr, pr) in p.iter_mut().enumerate() {
                *pr += q[j] * (r[rr][0] * a[0] + r[rr][1] * a[1] + r[rr][2] * a[2]);
            }
        }
        let l = e.link[j];
        for (rr, pr) in p.iter_mut().enumerate() {
            *pr += r[rr][0] * l[0] + r[rr][1] * l[1] + r[rr][2] * l[2];
        }
    }
    p
}

/// 회전반경: 관절 범위 Φ → 끝 반경 (회전은 거리 보존 |e^{φK} − I| ≤ |φ|)
pub fn rot_radius(e: &Env, phi: &[f64]) -> f64 {
    let (mut sum, mut rho) = (0.0, 0.0);
    for j in 0..e.n {
        if e.kind[j] == 0 {
            sum += phi[j];
        } else {
            rho += phi[j] + pbound(e, j) * sum;
        }
        rho += e.len[j] * sum;
    }
    rho
}

/// 이항계수
pub fn binom(n: usize, k: usize) -> f64 {
    (1..=k).fold(1.0, |r, i| r * (n - k + i) as f64 / i as f64)
}

/// 벨 점화식 Y_{n+1} = Σ_m C(n,m) Y_{n−m} x_{m+1}
pub fn bell(x: &[f64; 5]) -> [f64; 6] {
    let mut y = [1.0, 0.0, 0.0, 0.0, 0.0, 0.0];
    for n in 0..5 {
        y[n + 1] = (0..=n).map(|m| binom(n, m) * y[n - m] * x[m]).sum();
    }
    y
}

/// 끝미분상한: 관절 1..5 계 상한 → 끝점 1..5 계 상한
pub fn tipderiv(e: &Env, d: &[[f64; 5]]) -> [f64; 5] {
    let mut x = [0.0; 5];
    let mut out = [0.0; 5];
    for j in 0..e.n {
        if e.kind[j] == 0 {
            for m in 0..5 {
                x[m] += d[j][m];
            }
        } else {
            let y = bell(&x);
            let mut qd = [0.0; 6];
            qd[0] = pbound(e, j);
            qd[1..].copy_from_slice(&d[j]);
            for k in 1..=5 {
                for m in 0..=k {
                    out[k - 1] += binom(k, m) * qd[m] * y[k - m];
                }
            }
        }
        let y = bell(&x);
        for k in 0..5 {
            out[k] += e.len[j] * y[k + 1];
        }
    }
    out
}

/// 미분 점화식 ①: s → (s, 2s/T₁, 4s/(T₁T₂), 8s/(T₁T₂T₃))
pub fn dbounds(s: f64, t: &[f64; 3]) -> [f64; 4] {
    let b1 = 2.0 * s / t[0];
    let b2 = 2.0 * b1 / t[1];
    [s, b1, b2, 2.0 * b2 / t[2]]
}

/// 모자적분_k(u): [(u+h)₊^{k+1} − 2u₊^{k+1} + (u−h)₊^{k+1}] / ((k+1)!·h)  (u ≥ h 는 짝수 항만 — 큰 수끼리 빼지 않게)
pub fn hatint(k: usize, u: f64, h: f64) -> f64 {
    let n = k + 1;
    let f: f64 = (2..=n).map(|i| i as f64).product();
    if u <= -h {
        return 0.0;
    }
    if u >= h {
        let r: f64 = (2..=n).step_by(2).map(|i| 2.0 * binom(n, i) * u.powi((n - i) as i32) * h.powi(i as i32)).sum();
        return r / (f * h);
    }
    let mut r = (u + h).powi(n as i32);
    if u > 0.0 {
        r -= 2.0 * u.powi(n as i32);
    }
    r / (f * h)
}

/// 계획: 지난 K+1 표본(앞은 0) + 이번 v1 + 0 까지 제동 사슬, 표본 시각 t_j = (j − K)·h, 모멘트 누적합
pub struct Plan {
    pub v: Vec<Vec<f64>>,
    pub tj: Vec<f64>,
    pub k: usize,
    /// moments[r][j][i] = Σ_{l<j} V_l t_l^r
    moments: [Vec<Vec<f64>>; 4],
}

impl Plan {
    pub fn new(e: &Env, hist: &[Vec<f64>], v1: &[f64]) -> Option<Plan> {
        let k = e.history_len();
        let mut v: Vec<Vec<f64>> = Vec::new();
        for r in 0..=k {
            let src = hist.len() as isize - (k as isize + 1) + r as isize;
            v.push(if src >= 0 { hist[src as usize].clone() } else { vec![0.0; e.n] });
        }
        v.push(v1.to_vec());
        let mut cur = v1.to_vec();
        while maxabs(&cur) > 0.0 && v.len() < k + 2 + 400 {
            cur = brake(e, &cur);
            v.push(cur.clone());
        }
        if v.len() > MAX_SAMPLES {
            return None;
        }
        Some(Plan::from_samples(e, v, k))
    }

    /// 표본 v (v[k] 가 지금 t = 0) 로 계획을 만든다 — 모멘트 누적합까지
    pub fn from_samples(e: &Env, v: Vec<Vec<f64>>, k: usize) -> Plan {
        let tj: Vec<f64> = (0..v.len()).map(|j| (j as f64 - k as f64) * e.h).collect();
        let s = v.len();
        let mut moments: [Vec<Vec<f64>>; 4] = std::array::from_fn(|_| vec![vec![0.0; e.n]; s + 1]);
        for j in 0..s {
            for i in 0..e.n {
                let mut w = v[j][i];
                for mom in moments.iter_mut() {
                    mom[j + 1][i] = mom[j][i] + w;
                    w *= tj[j];
                }
            }
        }
        Plan { v, tj, k, moments }
    }

    /// P_k(t) 관절 i: 모자 꼬리(t − t_j ≥ 2h)는 모멘트로 한 번에, 다음 네 표본은 직접
    pub fn pk(&self, k: usize, t: f64, i: usize, h: f64) -> f64 {
        let s = self.v.len() as isize;
        let mut ja = (t / h).floor() as isize + self.k as isize - 2;
        if ja > s - 1 {
            ja = s - 1;
        }
        let mut acc = 0.0;
        if ja >= 0 && k >= 1 {
            let c = (ja + 1) as usize;
            let (m0, m1, m2, m3) = (self.moments[0][c][i], self.moments[1][c][i], self.moments[2][c][i], self.moments[3][c][i]);
            acc = match k {
                1 => h * m0,
                2 => h * (t * m0 - m1),
                3 => h / 2.0 * (t * t * m0 - 2.0 * t * m1 + m2) + h * h * h / 12.0 * m0,
                _ => h / 6.0 * (t * t * t * m0 - 3.0 * t * t * m1 + 3.0 * t * m2 - m3) + h * h * h / 12.0 * (t * m0 - m1),
            };
        }
        let lo = (ja + 1).max(0);
        let hi = (ja + 4).min(s - 1);
        let mut j = lo;
        while j <= hi {
            acc += self.v[j as usize][i] * hatint(k, t - self.tj[j as usize], h);
            j += 1;
        }
        acc
    }

    /// 이동평균 세 번의 닫힌 식
    pub fn ma3(&self, e: &Env, k: usize, t: f64, i: usize) -> f64 {
        let mut s = 0.0;
        for a in 0..8u32 {
            let mut sh = 0.0;
            let mut sg = 1.0;
            for (b, tb) in e.t.iter().enumerate() {
                if a & (1 << b) != 0 {
                    sh += tb;
                    sg = -sg;
                }
            }
            s += sg * self.pk(k, t - sh, i, e.h);
        }
        s / (e.t[0] * e.t[1] * e.t[2])
    }
}

/// 칸 수 L: 5계 나머지 C·τ⁵/5! ≤ 1e−7 이 될 때까지 반씩 (2 … 64)
pub fn cells(e: &Env, smax: f64) -> usize {
    let c = dbounds(smax.max(1e-12), &e.t)[3];
    let mut l = 2usize;
    while l < 64 && c * (e.h / l as f64).powi(5) / 120.0 > 1e-7 {
        l *= 2;
    }
    l
}

/// 지난이동: 지난 '걸음' 주기(t = −걸음·h … 0) 동안 관절이 옮겨 간 양 (파이썬 모델5.지난이동 과 같은 뜻)
///   표본은 지금까지의 v_ref (마지막이 지금). 오래된 쪽은 0 으로 채운다
pub fn past_disp(e: &Env, samples: &[Vec<f64>], steps: usize) -> Vec<f64> {
    let k = e.history_len();
    let want = k + 1 + steps;
    let mut v: Vec<Vec<f64>> = Vec::with_capacity(want);
    for r in 0..want {
        let src = samples.len() as isize - want as isize + r as isize;
        v.push(if src >= 0 { samples[src as usize].clone() } else { vec![0.0; e.n] });
    }
    let p = Plan::from_samples(e, v, k + steps);
    let t0 = -(steps as f64) * e.h;
    (0..e.n).map(|i| p.ma3(e, 4, 0.0, i) - p.ma3(e, 4, t0, i)).collect()
}

fn le_tol(x: f64, lim: f64, tol: f64) -> bool {
    x <= lim + tol * (1.0 + lim.abs())
}

/// 금지구 (x, y, z, 반지름)
pub type Sphere = [f64; 4];

/// 가능표 결과: 제약 8개 + 칸 수 + 점 수
#[derive(Debug, Clone, PartialEq)]
pub struct Table {
    pub flags: [bool; 8],
    pub cells: usize,
    pub points: usize,
    /// 진단 수치 (끝까지 계산했을 때) — 파이썬 명세의 같은 양과 맞대 보는 데 쓴다 (DIAG 순서)
    pub diag: Vec<f64>,
}

/// 진단 수치 이름 (Table.diag 순서) — 황금 파일 비교용
pub const DIAG: [&str; 36] = [
    "칸수", "점수", "Φ최대", "ρ최대", "중심합x", "중심합y", "중심합z", "속도반경최대", "끝미분1", "끝미분2", "끝미분3", "끝미분4",
    "끝미분5", "지난끝미분3", "립", "끝속도상한", "지난끝속도상한", "Δq절대합", "관절여유최소", "작업여유최소", "접촉여유최소",
    "금지구여유최소", "힘률최대", "지금끝x", "지금끝y", "지금끝z", "기울기최대", "가속도최대", "저크최대", "스냅최대",
    "지금관절아래합", "지금관절위합", "지금작업아래합", "지금작업위합", "지금접촉", "지금금지구합",
];

/// 기울기 (관절마다 max|ΔV|/h) — from..to 표본 사이
fn slopes(p: &Plan, n: usize, to: usize, h: f64) -> Vec<f64> {
    (0..n).map(|i| (1..to).fold(0.0, |m: f64, j| m.max((p.v[j][i] - p.v[j - 1][i]).abs())) / h).collect()
}

/// 가능표 (제약 8개, 끝까지 계산)
pub fn table(e: &Env, q: &[f64], hist: &[Vec<f64>], v1: &[f64], margin: f64, sph: &[Sphere], tol: f64) -> Option<Table> {
    table_impl(e, q, hist, v1, margin, sph, tol, false)
}

/// 모두 참인가만 (제약 하나라도 거짓이면 바로 멈춤 — 결정의 이분법용)
pub fn all_ok(e: &Env, q: &[f64], hist: &[Vec<f64>], v1: &[f64], margin: f64, sph: &[Sphere]) -> Option<bool> {
    Some(table_impl(e, q, hist, v1, margin, sph, 0.0, true)?.flags.iter().all(|x| *x))
}

#[allow(clippy::too_many_arguments)]
fn table_impl(e: &Env, q: &[f64], hist: &[Vec<f64>], v1: &[f64], margin: f64, sph: &[Sphere], tol: f64, early: bool) -> Option<Table> {
    let n = e.n;
    let p = Plan::new(e, hist, v1)?;
    let s = p.v.len();
    let k = p.k;
    let st = e.t[0] + e.t[1] + e.t[2];
    let sl = slopes(&p, n, s, e.h);
    let bnd: Vec<[f64; 4]> = sl.iter().map(|x| dbounds(*x, &e.t)).collect();
    let l = cells(e, sl.iter().fold(0.0, |m: f64, x| m.max(*x)));
    let tau = e.h / l as f64;
    let endt = (s - k) as f64 * e.h + st;
    let np = (endt / tau - 1e-9).ceil() as usize + 1; // 정수 근처에서 세 채널이 같은 점 수를 고르게
    let vmx: Vec<f64> = (0..n).map(|i| p.v.iter().fold(0.0, |m: f64, r| m.max(r[i].abs()))).collect();
    let pmx: Vec<f64> = (0..n).map(|i| p.v[..=k].iter().fold(0.0, |m: f64, r| m.max(r[i].abs()))).collect();
    let okv = le_tol(maxabs(&vmx), e.vmax.max(maxabs(&pmx)), tol);
    let oke = le_tol(tipspeed(e, &vmx), e.emax.max(tipspeed(e, &pmx)), tol);
    if early && !(okv && oke) {
        return Some(Table { flags: [okv, oke, false, false, false, false, false, false], cells: l, points: np, diag: vec![] });
    }
    let lip = lipschitz(e);
    let mg = margin + 2.0 * e.e;
    let c0 = fk(e, q);
    let rho0 = lip * mg;
    let fl = e.surf + e.svar - e.fmax / e.k;
    let base: Vec<f64> = (0..n).map(|i| p.ma3(e, 4, 0.0, i)).collect();
    let (mut okj, mut okw, mut okf, mut oks, mut okr) = (true, true, true, true, true);
    let mut phi = vec![0.0; n];
    let mut om = vec![0.0; n];
    let mut qp = vec![0.0; n];
    // 지금(움직이기 전) 이미 넘쳐 있는 양 — "그보다 나빠지지 않기" 의 기준 (raw: 음수면 여유)
    let jnow: Vec<[f64; 2]> = (0..n).map(|i| [e.qlo[i] - (q[i] - mg), (q[i] + mg) - e.qhi[i]]).collect();
    let wnow: [[f64; 2]; 3] = std::array::from_fn(|c| [e.wlo[c] - (c0[c] - rho0), (c0[c] + rho0) - e.whi[c]]);
    let fnow = fl - (c0[2] - rho0);
    let snow: Vec<f64> = sph
        .iter()
        .map(|b| b[3].min(((c0[0] - b[0]).powi(2) + (c0[1] - b[1]).powi(2) + (c0[2] - b[2]).powi(2)).sqrt() - rho0))
        .collect();
    // 진단 누적
    let (mut phimax, mut rhomax, mut ommax, mut sumd0, mut rmax) = (0.0f64, 0.0f64, 0.0f64, 0.0f64, 0.0f64);
    let mut csum = [0.0f64; 3];
    let mut dmax = [0.0f64; 3]; // 2·3·4 계 미분 크기의 최댓값
    let (mut jmin, mut wmin, mut fmin, mut smin) = (f64::INFINITY, f64::INFINITY, f64::INFINITY, f64::INFINITY);
    for pt in 0..np {
        let t = pt as f64 * tau;
        for i in 0..n {
            let d0 = p.ma3(e, 4, t, i) - base[i];
            let d: [f64; 4] = std::array::from_fn(|m| p.ma3(e, 3 - m, t, i).abs());
            for m in 0..3 {
                dmax[m] = dmax[m].max(d[m + 1]);
            }
            phi[i] = d[0] * tau + d[1] * tau * tau / 2.0 + d[2] * tau.powi(3) / 6.0 + d[3] * tau.powi(4) / 24.0 + bnd[i][3] * tau.powi(5) / 120.0;
            om[i] = d[0] + d[1] * tau + d[2] * tau * tau / 2.0 + d[3] * tau.powi(3) / 6.0 + bnd[i][3] * tau.powi(4) / 24.0;
            qp[i] = q[i] + d0;
            sumd0 += d0.abs();
            phimax = phimax.max(phi[i]);
        }
        let ctr = fk(e, &qp);
        let rho = rot_radius(e, &phi) + lip * mg;
        let omr = rot_radius(e, &om);
        rhomax = rhomax.max(rho);
        ommax = ommax.max(omr);
        // 관절한계: 넘는 양(양수면 넘침)을 한 번만 계산해 판단과 진단에 같이 쓴다
        for i in 0..n {
            let vlo = e.qlo[i] - (qp[i] - phi[i] - mg);
            let vhi = (qp[i] + phi[i] + mg) - e.qhi[i];
            jmin = jmin.min(-vlo).min(-vhi);
            if !le_tol(vlo, jnow[i][0].max(0.0) + 1e-12, tol) || !le_tol(vhi, jnow[i][1].max(0.0) + 1e-12, tol) {
                okj = false;
            }
        }
        // 작업공간 6 면
        for c in 0..3 {
            csum[c] += ctr[c];
            let vlo = e.wlo[c] - (ctr[c] - rho);
            let vhi = (ctr[c] + rho) - e.whi[c];
            wmin = wmin.min(-vlo).min(-vhi);
            if !le_tol(vlo, wnow[c][0].max(0.0) + 1e-12, tol) || !le_tol(vhi, wnow[c][1].max(0.0) + 1e-12, tol) {
                okw = false;
            }
        }
        // 접촉힘
        let vf = fl - (ctr[2] - rho);
        fmin = fmin.min(-vf);
        if !le_tol(vf, fnow.max(0.0) + 1e-12, tol) {
            okf = false;
        }
        // 금지구: 지금 지키는 거리 keep = min(반지름, 지금 거리) 보다 가까워지면 안 됨
        for (b, keep) in sph.iter().zip(&snow) {
            let dist = ((ctr[0] - b[0]).powi(2) + (ctr[1] - b[1]).powi(2) + (ctr[2] - b[2]).powi(2)).sqrt() - rho;
            smin = smin.min(dist - keep);
            if !le_tol(keep - 1e-12, dist, tol) {
                oks = false;
            }
        }
        // 힘률: 표면까지 남은 높이 near (음수면 닿을 수 있음) — 진단은 허용 없이, 판단은 허용만큼 덜 닿는 것으로
        let near = (ctr[2] - rho) - (e.surf + e.svar);
        if near < 0.0 {
            rmax = rmax.max(e.k * omr);
            if near < -tol && !le_tol(e.k * omr, e.fdot, tol) {
                okr = false;
            }
        }
        if early && !(okj && okw && okf && oks && okr) {
            break;
        }
    }
    let d: Vec<[f64; 5]> = (0..n).map(|i| [vmx[i], bnd[i][0], bnd[i][1], bnd[i][2], bnd[i][3]]).collect();
    let psl = slopes(&p, n, k + 1, e.h);
    let dp: Vec<[f64; 5]> = (0..n)
        .map(|i| {
            let b = dbounds(psl[i], &e.t);
            [pmx[i], b[0], b[1], b[2], b[3]]
        })
        .collect();
    let td = tipderiv(e, &d);
    let tdp = tipderiv(e, &dp);
    let okj3 = le_tol(td[2], e.ejerk.max(tdp[2]), tol);
    let smax = sl.iter().fold(0.0, |m: f64, x| m.max(*x));
    let diag = vec![
        l as f64, np as f64, phimax, rhomax, csum[0], csum[1], csum[2], ommax, td[0], td[1], td[2], td[3], td[4], tdp[2], lip,
        tipspeed(e, &vmx), tipspeed(e, &pmx), sumd0, jmin, wmin, fmin, smin, rmax, c0[0], c0[1], c0[2], smax, dmax[0], dmax[1], dmax[2],
        jnow.iter().map(|x| x[0]).sum(), jnow.iter().map(|x| x[1]).sum(), wnow.iter().map(|x| x[0]).sum(), wnow.iter().map(|x| x[1]).sum(),
        fnow, snow.iter().sum(),
    ];
    Some(Table { flags: [okv, oke, okj, okw, okf, oks, okr, okj3], cells: l, points: np, diag })
}

/// 결정 결과
#[derive(Debug, Clone, PartialEq)]
pub struct Decision {
    pub s: f64,
    pub v: Vec<f64>,
    pub flags: [bool; 8],
    pub certified: bool,
}

/// 결정: 1 을 먼저, 아니면 제동과 율제한 사이를 이분법 (파이썬 모델5.결정 과 같은 순서)
pub fn decide(e: &Env, q: &[f64], hist: &[Vec<f64>], cmd: &[f64], margin: f64, sph: &[Sphere], iters: usize) -> Option<Decision> {
    let v0 = hist.last()?.clone();
    let br = brake(e, &v0);
    let rl = ratelimit(e, &v0, cmd);
    // 모두 참이면 멈춘 곳이 없으니 끝까지 계산한 표와 같다
    let t1 = table_impl(e, q, hist, &rl, margin, sph, 0.0, true)?;
    if t1.flags.iter().all(|x| *x) {
        return Some(Decision { s: 1.0, v: rl, flags: t1.flags, certified: true });
    }
    let mix = |s: f64| -> Vec<f64> { br.iter().zip(&rl).map(|(a, b)| a + s * (b - a)).collect() };
    let (mut lo, mut hi) = (0.0, 1.0);
    for _ in 0..iters {
        let mid = 0.5 * (lo + hi);
        if all_ok(e, q, hist, &mix(mid), margin, sph)? {
            lo = mid;
        } else {
            hi = mid;
        }
    }
    let v = mix(lo);
    let t = table(e, q, hist, &v, margin, sph, 0.0)?;
    let certified = t.flags.iter().all(|x| *x);
    Some(Decision { s: lo, v, flags: t.flags, certified })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn env6() -> Env {
        // 단순한 3 관절 회전 팔 (z, y, y 축)
        let mut a = vec![0.01, 0.0, 5000.0, 20.0, 2.0, 1.5, -1.0, -1.0, -1.0, 1.0, 1.0, 1.0, 0.0005, 0.005, 20.0, 20.0];
        a.extend([0.0, 0.0, 0.0]);
        a.extend([0.0, 0.0, 1.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0]);
        a.extend([0.0, 0.0, 0.3, 0.4, 0.0, 0.0, 0.3, 0.0, 0.0]);
        a.extend([0.3, 0.4, 0.3]);
        a.extend([-3.0, -3.0, -3.0]);
        a.extend([3.0, 3.0, 3.0]);
        a.extend([0.005, 0.02, 0.01, 400.0, 5000.0]);
        Env::from_array(&a, 3).expect("env")
    }

    #[test]
    fn hatint_matches_raw_formula_and_area() {
        let h = 0.01;
        for k in 0..5 {
            for u in [-0.02, -0.005, 0.0, 0.004, 0.01, 0.013, 0.05] {
                let n = k + 1;
                let f: f64 = (2..=n).map(|i| i as f64).product();
                let pp = |x: f64| if x > 0.0 { x.powi(n as i32) } else { 0.0 };
                let raw = (pp(u + h) - 2.0 * pp(u) + pp(u - h)) / (f * h);
                assert!((hatint(k, u, h) - raw).abs() < 1e-15, "k={k} u={u}");
            }
        }
        assert!((hatint(1, 1.0, h) - h).abs() < 1e-15); // 모자의 넓이 = h
    }

    #[test]
    fn bell_recurrence_matches_closed_form() {
        let x = [0.3, -0.2, 0.5, 0.1, 0.7];
        let y = bell(&x);
        let (x1, x2, x3) = (x[0], x[1], x[2]);
        assert!((y[3] - (x3 + 3.0 * x1 * x2 + x1.powi(3))).abs() < 1e-15);
        assert!((y[2] - (x2 + x1 * x1)).abs() < 1e-15);
    }

    #[test]
    fn brake_reaches_zero_and_ratelimit_clips() {
        let e = env6();
        let mut v = vec![0.5, -0.3, 0.1];
        let mut steps = 0;
        while maxabs(&v) > 0.0 {
            v = brake(&e, &v);
            steps += 1;
            assert!(steps < 100);
        }
        let r = ratelimit(&e, &[0.0, 0.0, 0.0], &[1.0, -1.0, 0.1]);
        assert_eq!(r, vec![0.2, -0.2, 0.1]);
    }

    #[test]
    fn filtered_velocity_reaches_command_and_stops() {
        // 일정한 지령 0.1 이 오래 이어진 뒤: 속도(m=1)는 0.1, 가속도(m=2)는 0
        let e = env6();
        let hist: Vec<Vec<f64>> = vec![vec![0.1, 0.0, 0.0]; 20];
        let p = Plan::new(&e, &hist, &[0.1, 0.0, 0.0]).expect("plan");
        assert!((p.ma3(&e, 3, 0.0, 0) - 0.1).abs() < 1e-12);
        assert!(p.ma3(&e, 2, 0.0, 0).abs() < 1e-9);
        // 제동 사슬 끝 뒤에는 멈춤
        let tend = (p.v.len() - p.k) as f64 * e.h + 0.04;
        assert!(p.ma3(&e, 3, tend, 0).abs() < 1e-12);
    }

    #[test]
    fn decide_brakes_when_command_breaks_a_sphere_and_is_certified_at_rest() {
        let e = env6();
        let hist = vec![vec![0.0; 3]; 8];
        let q = [0.0, 0.2, 0.3];
        let d = decide(&e, &q, &hist, &[0.5, 0.0, 0.0], 0.001, &[], 10).expect("d");
        assert!(d.certified && d.s == 1.0);
        let c = fk(&e, &q);
        let sph = [[c[0], c[1] + 0.02, c[2], 0.01]];
        let d2 = decide(&e, &q, &hist, &[0.0, 0.0, 0.0], 0.001, &sph, 10).expect("d2");
        assert!(d2.certified, "정지 상태는 언제나 인증");
        let t = table(&e, &q, &hist, &[3.0, 0.0, 0.0], 0.001, &[], 0.0).expect("t");
        assert!(!t.flags[0], "율제한 없이 넣은 3 rad/s 는 최대관절속도 2 를 넘는다");
    }

    #[test]
    fn past_disp_of_steady_velocity_is_h_times_v() {
        let e = env6();
        let hist: Vec<Vec<f64>> = vec![vec![0.1, -0.2, 0.0]; 30];
        let d = past_disp(&e, &hist, 2);
        assert!((d[0] - 0.1 * 2.0 * e.h).abs() < 1e-14 && (d[1] + 0.2 * 2.0 * e.h).abs() < 1e-14 && d[2].abs() < 1e-15);
        // 처음부터 시작하면 (앞이 0) 필터 지연만큼 덜 간다
        let d0 = past_disp(&e, &[vec![0.1, 0.0, 0.0]], 1);
        assert!(d0[0] > 0.0 && d0[0] < 0.1 * e.h);
    }

    // env6 와 같은 팔이되 관절 3 이 직동 (아래 시험이 한 칸씩 바꾼다)
    fn arr6() -> Vec<f64> {
        let mut a = vec![0.01, 0.0, 5000.0, 20.0, 2.0, 1.5, -1.0, -1.0, -1.0, 1.0, 1.0, 1.0, 0.0005, 0.005, 20.0, 20.0];
        a.extend([0.0, 0.0, 1.0]);
        a.extend([0.0, 0.0, 1.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0]);
        a.extend([0.0, 0.0, 0.3, 0.4, 0.0, 0.0, 0.3, 0.0, 0.0]);
        a.extend([0.3, 0.4, 0.3]);
        a.extend([-3.0, -3.0, -0.5]);
        a.extend([3.0, 3.0, 0.5]);
        a.extend([0.005, 0.02, 0.01, 400.0, 5000.0]);
        a
    }

    #[test]
    fn env_rejects_each_bad_field_alone() {
        let a = arr6();
        assert!(Env::from_array(&a, 3).is_some());
        assert!(Env::from_array(&a, 0).is_none(), "n = 0");
        // n = 13 은 길이가 맞아도 거부, n = 12 는 받는다
        let mk = |n: usize| {
            let mut v = vec![0.0; 16 + 10 * n + 5];
            v[0] = 0.01;
            v[15] = 1.0;
            let t0 = 16 + 10 * n;
            v[t0] = 0.01;
            v[t0 + 1] = 0.01;
            v[t0 + 2] = 0.01;
            v
        };
        assert!(Env::from_array(&mk(12), 12).is_some(), "n = 12");
        assert!(Env::from_array(&mk(13), 13).is_none(), "n = 13");
        assert!(Env::from_array(&a[..a.len() - 1], 3).is_none(), "길이");
        // 주기·제동가속·필터가 0 이면 하나씩 따로 거부
        for idx in [0usize, 15] {
            let mut b = a.clone();
            b[idx] = 0.0;
            assert!(Env::from_array(&b, 3).is_none(), "칸 {idx} = 0");
        }
        let mut b = a.clone();
        let t0 = a.len() - 5;
        b[t0 + 1] = 0.0; // 가장 짧은 필터(정렬 뒤 t[2]) = 0
        assert!(Env::from_array(&b, 3).is_none(), "필터 0");
        let mut b = a.clone();
        b[16] = 2.0;
        assert!(Env::from_array(&b, 3).is_none(), "종류 2");
    }

    #[test]
    fn lipschitz_tipspeed_radius_with_prismatic_after_two_rotaries() {
        let e = Env::from_array(&arr6(), 3).expect("env");
        let b = pbound(&e, 2);
        assert!((b - 1.5).abs() < 1e-15);
        assert!((lipschitz(&e) - (0.3 + 0.4 * 2.0 + (1.0 + b * 2.0) + 0.3 * 2.0)).abs() < 1e-14);
        assert!((tipspeed(&e, &[1.0, 2.0, 3.0]) - (0.3 + 0.4 * 3.0 + (3.0 + b * 3.0) + 0.3 * 3.0)).abs() < 1e-14);
        assert!((rot_radius(&e, &[0.1, 0.2, 0.3]) - (0.3 * 0.1 + 0.4 * 0.3 + (0.3 + b * 0.3) + 0.3 * 0.3)).abs() < 1e-14);
    }

    #[test]
    fn fk_matches_rodrigues_with_tilted_axes() {
        // 좌표축이 아닌 기울어진 축 — R = cosθ·I + sinθ·[a]× + (1 − cosθ)·aaᵀ 로 따로 계산해 맞댄다
        let mut a = arr6();
        let ax = [[0.6, 0.0, 0.8], [0.0, 0.6, 0.8], [0.48, 0.6, 0.64]];
        for j in 0..3 {
            a[19 + 3 * j..22 + 3 * j].copy_from_slice(&ax[j]);
        }
        a[18] = 0.0; // 모두 회전
        a[28..37].copy_from_slice(&[0.1, 0.2, 0.3, 0.3, -0.1, 0.2, -0.2, 0.1, 0.4]);
        let e = Env::from_array(&a, 3).expect("env");
        let q: [f64; 3] = [0.7, -1.1, 0.4];
        let mut r = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]];
        let mut p = [0.0; 3];
        for j in 0..3 {
            let (c, s, u) = (q[j].cos(), q[j].sin(), ax[j]);
            let kx = [[0.0, -u[2], u[1]], [u[2], 0.0, -u[0]], [-u[1], u[0], 0.0]];
            let g: [[f64; 3]; 3] = std::array::from_fn(|i| std::array::from_fn(|k| (if i == k { c } else { 0.0 }) + s * kx[i][k] + (1.0 - c) * u[i] * u[k]));
            let rr: [[f64; 3]; 3] = std::array::from_fn(|i| std::array::from_fn(|k| (0..3).map(|m| r[i][m] * g[m][k]).sum()));
            r = rr;
            let l = [a[28 + 3 * j], a[29 + 3 * j], a[30 + 3 * j]];
            for i in 0..3 {
                p[i] += (0..3).map(|m| r[i][m] * l[m]).sum::<f64>();
            }
        }
        let got = fk(&e, &q);
        for i in 0..3 {
            assert!((got[i] - p[i]).abs() < 1e-14, "좌표 {i}: {} / {}", got[i], p[i]);
        }
        // 직동(관절 1 을 직동으로): 기울어진 축 방향으로 q 만큼
        let mut b = a.clone();
        b[16] = 1.0;
        let e2 = Env::from_array(&b, 3).expect("env");
        let p0 = fk(&e2, &[0.0, 0.3, -0.2]);
        let p1 = fk(&e2, &[0.25, 0.3, -0.2]);
        for i in 0..3 {
            assert!((p1[i] - p0[i] - 0.25 * ax[0][i]).abs() < 1e-15);
        }
        // 회전 둘 뒤의 직동(관절 3): 기울어진 축이 돌아간 방향으로 정확히 0.25 (회전은 길이를 바꾸지 않음)
        let mut c3 = a.clone();
        c3[18] = 1.0;
        let e3 = Env::from_array(&c3, 3).expect("env");
        let r0 = fk(&e3, &[0.7, -1.1, 0.0]);
        let r1 = fk(&e3, &[0.7, -1.1, 0.25]);
        let len = ((r1[0] - r0[0]).powi(2) + (r1[1] - r0[1]).powi(2) + (r1[2] - r0[2]).powi(2)).sqrt();
        assert!((len - 0.25).abs() < 1e-15, "{len}");
        // 방향까지: p1 − p0 = 0.25 · R₂·a₃ (R₂ = 앞 두 회전을 로드리게스 식으로 따로 곱한 것)
        let rod = |u: [f64; 3], th: f64| -> [[f64; 3]; 3] {
            let (c, s) = (th.cos(), th.sin());
            let kx = [[0.0, -u[2], u[1]], [u[2], 0.0, -u[0]], [-u[1], u[0], 0.0]];
            std::array::from_fn(|i| std::array::from_fn(|k| (if i == k { c } else { 0.0 }) + s * kx[i][k] + (1.0 - c) * u[i] * u[k]))
        };
        let (g0, g1) = (rod(ax[0], 0.7), rod(ax[1], -1.1));
        let r2: [[f64; 3]; 3] = std::array::from_fn(|i| std::array::from_fn(|k| (0..3).map(|m| g0[i][m] * g1[m][k]).sum()));
        for i in 0..3 {
            let want = 0.25 * (0..3).map(|m| r2[i][m] * ax[2][m]).sum::<f64>();
            assert!((r1[i] - r0[i] - want).abs() < 1e-14, "직동 방향 {i}: {} / {want}", r1[i] - r0[i]);
        }
    }

    #[test]
    fn cells_doubles_up_to_64() {
        // 기울기가 클수록 칸이 2 배씩: 2, 4, 8, 16 … (더하기가 아니라 곱하기)
        let e = env6();
        let ls: Vec<usize> = [1e-3, 30.0, 300.0, 3e3, 3e4, 3e5, 1e9].iter().map(|s| cells(&e, *s)).collect();
        assert!(ls.iter().all(|l| l.is_power_of_two() && *l >= 2 && *l <= 64), "{ls:?}");
        assert_eq!(ls[0], 2);
        assert_eq!(*ls.last().unwrap(), 64);
        assert!(ls.windows(2).all(|w| w[0] <= w[1]));
        assert!(ls.contains(&8) && ls.contains(&16), "{ls:?}");
    }

    #[test]
    fn le_tol_is_lenient_by_tol_only() {
        assert!(le_tol(1.0, 1.0, 0.0));
        assert!(!le_tol(1.0 + 1e-12, 1.0, 0.0));
        assert!(le_tol(1.0 + 1e-3, 1.0, 1e-3)); // 1 + 1e−3·(1 + 1)
        assert!(le_tol(1.0 + 1.9e-3, 1.0, 1e-3));
        assert!(!le_tol(1.0 + 2.1e-3, 1.0, 1e-3));
        assert!(le_tol(-2.0 + 2.9e-3, -2.0, 1e-3)); // |lim| = 2 → 허용 3e−3
        assert!(!le_tol(-2.0 + 3.1e-3, -2.0, 1e-3));
    }

    #[test]
    fn pk_derivative_order_zero_is_the_velocity_ramp() {
        // P_0 = v_ref 자체: 표본 사이 선분 — k = 0 갈래(모멘트를 쓰지 않음)가 맞는가
        let e = env6();
        let hist: Vec<Vec<f64>> = (0..12).map(|j| vec![0.01 * j as f64, 0.0, 0.0]).collect();
        let p = Plan::new(&e, &hist, &[0.12, 0.0, 0.0]).expect("plan");
        for t in [-0.035, -0.0125, -0.004, 0.0, 0.003] {
            let want = 0.11 + t / e.h * 0.01; // 지금(t = 0) 표본 0.11, 기울기 0.01/h 의 선분
            assert!((p.pk(0, t, 0, e.h) - want).abs() < 1e-14, "t = {t}");
        }
    }

    #[test]
    fn bad_env_is_rejected() {
        assert!(Env::from_array(&[0.0; 10], 3).is_none());
    }
}
