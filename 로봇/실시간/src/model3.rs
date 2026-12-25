// [초보 안내] 공간(3차원) n 관절 팔의 2계 안전 결정을 Rust 로 옮긴 것 (명세: 로봇/공간/모델3.py).
// 같은 식을 같은 순서로 계산한다 — 삼각함수만 T(Libm 또는 Own) 로 바꿔 끼워 두 채널을 만든다.
// 미분 차수마다 관절을 하나씩 쌓는 점화식: 0계 R_j, 1계 ω_j·W_j, 2계 A_j, b² 계수 H.
//! 모델3 — 공간 n 관절 (회전·직동, 임의 축) 2계 결정

// 평면 모델의 관절 공간 도구 (제동·율제한·섞기·최대절댓값·삼각함수 바꿔 끼우기)
use crate::model::{all, maxabs, mix, pymax, pymin, Trig};

// 관절 종류
pub const REV: u8 = 0;
// 직동
pub const PRI: u8 = 1;
// 직동 변위 상한 여유 (모델3.직동여유)
const PRI_MARGIN: f64 = 1.0;

// 공간 환경 (모델3.환경3, 배열 순서는 커널3.환경배열)
#[derive(Clone, Debug)]
pub struct Env3 {
    pub h: f64,
    pub surf: f64,
    pub k: f64,
    pub fmax: f64,
    pub wmax: f64,
    pub vmax: f64,
    pub wlo: [f64; 3],
    pub whi: [f64; 3],
    pub e: f64,
    pub surfvar: f64,
    pub amax: f64,
    pub ab: f64,
    pub kind: Vec<u8>,
    pub axis: Vec<[f64; 3]>,
    pub link: Vec<[f64; 3]>,
    pub l: Vec<f64>,
    pub qlo: Vec<f64>,
    pub qhi: Vec<f64>,
}

impl Env3 {
    // 배열(16 + 10n)에서 읽기 — 길이·유한·종류(0·1)·단위 축(1e−12) 이 맞지 않으면 None
    pub fn from_array(a: &[f64]) -> Option<Env3> {
        if a.len() < 26 || !(a.len() - 16).is_multiple_of(10) {
            return None;
        }
        let n = (a.len() - 16) / 10;
        if n > 8 || a.iter().any(|x| !x.is_finite()) {
            return None;
        }
        let mut kind = Vec::with_capacity(n);
        let mut axis = Vec::with_capacity(n);
        let mut link = Vec::with_capacity(n);
        for j in 0..n {
            let kd = a[16 + j];
            if !(kd == 0.0 || kd == 1.0) {
                return None;
            }
            kind.push(if kd == 0.0 { REV } else { PRI });
            let ax = [a[16 + n + 3 * j], a[16 + n + 3 * j + 1], a[16 + n + 3 * j + 2]];
            if (ax[0] * ax[0] + ax[1] * ax[1] + ax[2] * ax[2] - 1.0).abs() > 1e-12 {
                return None;
            }
            axis.push(ax);
            link.push([a[16 + 4 * n + 3 * j], a[16 + 4 * n + 3 * j + 1], a[16 + 4 * n + 3 * j + 2]]);
        }
        Some(Env3 {
            h: a[0],
            surf: a[1],
            k: a[2],
            fmax: a[3],
            wmax: a[4],
            vmax: a[5],
            wlo: [a[6], a[7], a[8]],
            whi: [a[9], a[10], a[11]],
            e: a[12],
            surfvar: a[13],
            amax: a[14],
            ab: a[15],
            kind,
            axis,
            link,
            l: a[16 + 7 * n..16 + 8 * n].to_vec(),
            qlo: a[16 + 8 * n..16 + 9 * n].to_vec(),
            qhi: a[16 + 9 * n..16 + 10 * n].to_vec(),
        })
    }
    // 관절 수
    pub fn n(&self) -> usize {
        self.l.len()
    }
    // 관절 공간 틀이 쓰는 평면 모양 환경 (주기·한계·속도·힘·표면·가속 — 기구학 칸은 쓰이지 않는다)
    pub fn joint_env(&self) -> crate::model::Env {
        crate::model::Env {
            h: self.h,
            l: self.l.clone(),
            surf: self.surf,
            k: self.k,
            fmax: self.fmax,
            wmax: self.wmax,
            vmax: self.vmax,
            qlo: self.qlo.clone(),
            qhi: self.qhi.clone(),
            wlo: [self.wlo[0], self.wlo[1]],
            whi: [self.whi[0], self.whi[1]],
            e: self.e,
            surfvar: self.surfvar,
            amax: self.amax,
            ab: self.ab,
        }
    }
}

// 금지구
#[derive(Clone, Copy, Debug)]
pub struct Sphere {
    pub x: f64,
    pub y: f64,
    pub z: f64,
    pub r: f64,
}

// 3차원 벡터와 회전 행렬 (열 셋, R[k] 가 열 k)
type V3 = [f64; 3];
type Rot = [V3; 3];
const EYE: Rot = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]];

// 회전 행렬 Rot(a, θ) 의 [행][열] (모델3.회전행렬 과 같은 식)
fn rotm(a: &V3, c: f64, s: f64) -> [[f64; 3]; 3] {
    let (x, y, z) = (a[0], a[1], a[2]);
    let t = 1.0 - c;
    [
        [x * x + (1.0 - x * x) * c, t * x * y - s * z, t * x * z + s * y],
        [t * x * y + s * z, y * y + (1.0 - y * y) * c, t * y * z - s * x],
        [t * x * z - s * y, t * y * z + s * x, z * z + (1.0 - z * z) * c],
    ]
}

// 0계 점화식 한 칸 R ← R·Rot (새 열 k = Σ_m 열m·G[m][k])
fn turn(r: &Rot, a: &V3, c: f64, s: f64) -> Rot {
    let g = rotm(a, c, s);
    let mut o = [[0.0; 3]; 3];
    for k in 0..3 {
        for i in 0..3 {
            o[k][i] = r[0][i] * g[0][k] + r[1][i] * g[1][k] + r[2][i] * g[2][k];
        }
    }
    o
}

// R·v
fn apply(r: &Rot, v: &V3) -> V3 {
    [
        v[0] * r[0][0] + v[1] * r[1][0] + v[2] * r[2][0],
        v[0] * r[0][1] + v[1] * r[1][1] + v[2] * r[2][1],
        v[0] * r[0][2] + v[1] * r[1][2] + v[2] * r[2][2],
    ]
}

// a × b
fn cross(a: &V3, b: &V3) -> V3 {
    [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
}

// 직동 변위 상한 B_j
fn bound(env: &Env3, j: usize) -> f64 {
    pymax(env.qlo[j].abs(), env.qhi[j].abs()) + PRI_MARGIN
}

// 끝 위치 (0계 점화식)
pub fn tip<T: Trig>(env: &Env3, q: &[f64]) -> V3 {
    let mut r = EYE;
    let mut p = [0.0; 3];
    for j in 0..env.n() {
        if env.kind[j] == REV {
            r = turn(&r, &env.axis[j], T::cos(q[j]), T::sin(q[j]));
        } else {
            let a = apply(&r, &env.axis[j]);
            for i in 0..3 {
                p[i] += q[j] * a[i];
            }
        }
        let w = apply(&r, &env.link[j]);
        for i in 0..3 {
            p[i] += w[i];
        }
    }
    p
}

// 기울기 g (1계 점화식) 와 b² 계수 H (2계 상한 점화식) — (g, H)
pub fn slope<T: Trig>(env: &Env3, q: &[f64], v: &[f64]) -> (V3, f64) {
    let mut r = EYE;
    let mut w = [0.0; 3];
    let mut g = [0.0; 3];
    let (mut ww, mut aa, mut hh) = (0.0, 0.0, 0.0);
    for j in 0..env.n() {
        let a = apply(&r, &env.axis[j]);
        let u = env.h * v[j];
        if env.kind[j] == REV {
            for i in 0..3 {
                w[i] += u * a[i];
            }
            aa += u.abs() * ww;
            ww += u.abs();
            r = turn(&r, &env.axis[j], T::cos(q[j]), T::sin(q[j]));
        } else {
            let c = cross(&w, &a);
            for i in 0..3 {
                g[i] = g[i] + u * a[i] + q[j] * c[i];
            }
            hh = hh + 2.0 * u.abs() * ww + bound(env, j) * (aa + ww * ww);
        }
        let rl = apply(&r, &env.link[j]);
        let c = cross(&w, &rl);
        for i in 0..3 {
            g[i] += c[i];
        }
        hh += env.l[j] * (aa + ww * ww);
    }
    (g, hh)
}

// 립시츠 상수
pub fn lip(env: &Env3) -> f64 {
    let mut s = 0.0;
    let mut c = 0i32;
    for j in 0..env.n() {
        if env.kind[j] == REV {
            c += 1;
        } else {
            s += 1.0 + bound(env, j) * f64::from(c);
        }
        s += env.l[j] * f64::from(c);
    }
    s
}

// 기울기 불확실 U(d)
pub fn unc(env: &Env3, v: &[f64], d: f64) -> f64 {
    let (mut ss, mut ww, mut t) = (0.0, 0.0, 0.0);
    let mut c = 0i32;
    for j in 0..env.n() {
        let u = (env.h * v[j]).abs();
        if env.kind[j] == REV {
            ss += u * f64::from(c);
            ww += u;
            c += 1;
        } else {
            t += u * f64::from(c) + ww + bound(env, j) * (ss + ww * f64::from(c));
        }
        t += env.l[j] * (ss + ww * f64::from(c));
    }
    t * d
}

// 끝 속도 상한
pub fn tipspeed(env: &Env3, v: &[f64]) -> f64 {
    let (mut s, mut sum) = (0.0, 0.0);
    for j in 0..env.n() {
        if env.kind[j] == REV {
            sum += v[j].abs();
        } else {
            s += v[j].abs() + bound(env, j) * sum;
        }
        s += env.l[j] * sum;
    }
    s
}

// 제동 시그마·제동·율제한 (관절 공간 — 모델2 와 같은 식)
pub fn brake_sigma(env: &Env3, v: &[f64]) -> f64 {
    let m = maxabs(v) / (env.ab * env.h);
    if m <= 1.0 {
        return 0.0;
    }
    let k = m.ceil() - 1.0;
    k - k * (k + 1.0) / (2.0 * m)
}

// 한 주기 비례 제동
pub fn brake(env: &Env3, v: &[f64]) -> Vec<f64> {
    let m = maxabs(v);
    if m <= env.ab * env.h {
        return vec![0.0; v.len()];
    }
    let k = 1.0 - env.ab * env.h / m;
    v.iter().map(|x| x * k).collect()
}

// 율제한
pub fn ratelimit(env: &Env3, vp: &[f64], target: &[f64]) -> Vec<f64> {
    let a = env.amax * env.h;
    vp.iter()
        .zip(target)
        .map(|(p, t)| {
            let mut d = t - p;
            if d > a {
                d = a;
            }
            if d < -a {
                d = -a;
            }
            p + d
        })
        .collect()
}

// 경로 상자 (좌표마다 [아래, 위])
pub fn pathbox<T: Trig>(env: &Env3, q: &[f64], v: &[f64], d: f64, sig: f64) -> [[f64; 2]; 3] {
    let p = tip::<T>(env, q);
    let (g, hh) = slope::<T>(env, q, v);
    let ee = lip(env) * (d + 2.0 * env.e);
    let half = 0.5 * sig * sig * hh;
    let mut b = [[0.0; 2]; 3];
    for i in 0..3 {
        b[i][0] = pymin(p[i], p[i] + sig * g[i] - half) - ee;
        b[i][1] = pymax(p[i], p[i] + sig * g[i] + half) + ee;
    }
    b
}

// 면 하나: 좌표 c (0 x, 1 y, 2 z), 아래 면인가, 한계 값 — 인자 수를 줄이려고 묶었다
#[derive(Clone, Copy)]
pub struct Wall {
    pub c: usize,
    pub lower: bool,
    pub lim: f64,
}

// 면 가능
pub fn face<T: Trig>(env: &Env3, q: &[f64], v: &[f64], d: f64, sig: f64, w: Wall) -> bool {
    let Wall { c, lower, lim } = w;
    let b = pathbox::<T>(env, q, v, d, sig);
    if lower {
        if b[c][0] >= lim {
            return true;
        }
    } else if b[c][1] <= lim {
        return true;
    }
    let (g, hh) = slope::<T>(env, q, v);
    let gg = if lower { g[c] } else { -g[c] };
    let margin = gg - unc(env, v, d + env.e);
    if margin <= 0.0 {
        return false;
    }
    if hh <= 0.0 {
        return true;
    }
    sig <= 2.0 * margin / hh * (1.0 - 1e-9)
}

// 상자와 구 중심 거리 (파이썬 max(a, 0, b) 순서)
fn boxdist(b: &[[f64; 2]; 3], s: &Sphere) -> f64 {
    let ctr = [s.x, s.y, s.z];
    let mut dd = [0.0; 3];
    for i in 0..3 {
        let mut t = b[i][0] - ctr[i];
        if 0.0 > t {
            t = 0.0;
        }
        if ctr[i] - b[i][1] > t {
            t = ctr[i] - b[i][1];
        }
        dd[i] = t;
    }
    (dd[0] * dd[0] + dd[1] * dd[1] + dd[2] * dd[2]).sqrt()
}

// 금지구 가능
pub fn sphere_ok<T: Trig>(env: &Env3, q: &[f64], v: &[f64], d: f64, sig: f64, s: &Sphere) -> bool {
    if boxdist(&pathbox::<T>(env, q, v, d, sig), s) >= s.r {
        return true;
    }
    let p = tip::<T>(env, q);
    let (g, hh) = slope::<T>(env, q, v);
    let (ax, ay, az) = (p[0] - s.x, p[1] - s.y, p[2] - s.z);
    let da = (ax * ax + ay * ay + az * az).sqrt();
    let gn = (g[0] * g[0] + g[1] * g[1] + g[2] * g[2]).sqrt();
    let ee = lip(env) * (d + env.e);
    let gv = unc(env, v, d + env.e);
    let margin = ax * g[0] + ay * g[1] + az * g[2] - da * gv - ee * gn - ee * gv;
    if margin <= 0.0 {
        return false;
    }
    let curv = (da + ee) * hh;
    if curv <= 0.0 {
        return true;
    }
    sig <= 2.0 * margin / curv * (1.0 - 1e-9)
}

// 관절 한계 가능 (모델2 와 같음)
pub fn joint_ok(env: &Env3, q: &[f64], v: &[f64], d: f64, sig: f64) -> bool {
    let dj = d + 2.0 * env.e;
    for i in 0..env.n() {
        let nq = q[i] + sig * env.h * v[i];
        let lo0 = env.qlo[i] - (q[i] - dj);
        let lo1 = env.qlo[i] - (nq - dj);
        let hi0 = (q[i] + dj) - env.qhi[i];
        let hi1 = (nq + dj) - env.qhi[i];
        if !(lo1 <= pymax(0.0, lo0) + 1e-12) || !(hi1 <= pymax(0.0, hi0) + 1e-12) {
            return false;
        }
    }
    true
}

// 가능표 6 칸
pub fn table<T: Trig>(env: &Env3, q: &[f64], v: &[f64], d: f64, spheres: &[Sphere]) -> [bool; 6] {
    let sig = 1.0 + brake_sigma(env, v);
    let flim = env.surf + env.surfvar - env.fmax / env.k;
    let mut work = true;
    for c in 0..3 {
        if !(face::<T>(env, q, v, d, sig, Wall { c, lower: true, lim: env.wlo[c] })
            && face::<T>(env, q, v, d, sig, Wall { c, lower: false, lim: env.whi[c] }))
        {
            work = false;
        }
    }
    let mut sp = true;
    for s in spheres {
        if !sphere_ok::<T>(env, q, v, d, sig, s) {
            sp = false;
        }
    }
    [maxabs(v) <= env.wmax, tipspeed(env, v) <= env.vmax, joint_ok(env, q, v, d, sig), work,
     face::<T>(env, q, v, d, sig, Wall { c: 2, lower: true, lim: flim }), sp]
}

// 결정 (모델3.결정 — 이분 32 번)
pub fn decide<T: Trig>(env: &Env3, q: &[f64], vp: &[f64], cmd: &[f64], d: f64, spheres: &[Sphere]) -> crate::model::Decision {
    let br = brake(env, vp);
    let rl = ratelimit(env, vp, cmd);
    let t1 = table::<T>(env, q, &rl, d, spheres);
    if all(&t1) {
        return crate::model::Decision { s: 1.0, v: rl, table: t1, ok: true };
    }
    let (mut lo, mut hi) = (0.0, 1.0);
    for _ in 0..32 {
        let mid = 0.5 * (lo + hi);
        if all(&table::<T>(env, q, &mix(&br, &rl, mid), d, spheres)) {
            lo = mid;
        } else {
            hi = mid;
        }
    }
    let v = mix(&br, &rl, lo);
    let t = table::<T>(env, q, &v, d, spheres);
    crate::model::Decision { s: lo, ok: all(&t), v, table: t }
}

// 야코비 열들 (회전: z × (끝 − 관절 자리), 직동: z) — 제어용
fn jacobian<T: Trig>(env: &Env3, q: &[f64]) -> Vec<V3> {
    let n = env.n();
    let mut r = EYE;
    let mut p = [0.0; 3];
    let mut axes = Vec::with_capacity(n);
    let mut places = Vec::with_capacity(n);
    for j in 0..n {
        let a = apply(&r, &env.axis[j]);
        axes.push(a);
        places.push(p);
        if env.kind[j] == REV {
            r = turn(&r, &env.axis[j], T::cos(q[j]), T::sin(q[j]));
        } else {
            p = [p[0] + q[j] * a[0], p[1] + q[j] * a[1], p[2] + q[j] * a[2]];
        }
        let w = apply(&r, &env.link[j]);
        p = [p[0] + w[0], p[1] + w[1], p[2] + w[2]];
    }
    (0..n)
        .map(|i| {
            if env.kind[i] == REV {
                cross(&axes[i], &[p[0] - places[i][0], p[1] - places[i][1], p[2] - places[i][2]])
            } else {
                axes[i]
            }
        })
        .collect()
}

// 3 × 3 행렬식 (모델3.역기구학속도 의 행렬식 과 같은 순서)
fn det3(m: &[[f64; 3]; 3]) -> f64 {
    m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
        + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
}

// 감쇠 최소제곱 역기구학 (제어용)
pub fn ik<T: Trig>(env: &Env3, q: &[f64], tv: &[f64]) -> Vec<f64> {
    let j = jacobian::<T>(env, q);
    let damp = 0.02;
    let mut m = [[0.0; 3]; 3];
    for a in 0..3 {
        for b in 0..3 {
            let mut t = 0.0;
            for c in &j {
                t += c[a] * c[b];
            }
            m[a][b] = t + if a == b { damp * damp } else { 0.0 };
        }
    }
    let dd = det3(&m);
    let mut w = [0.0; 3];
    for k in 0..3 {
        let mut mk = m;
        for a in 0..3 {
            mk[a][k] = tv[a];
        }
        w[k] = det3(&mk) / dd;
    }
    j.iter().map(|c| c[0] * w[0] + c[1] * w[1] + c[2] * w[2]).collect()
}

// 참 접촉 힘 (끝 z 가 표면 아래로 들어간 깊이 × 강성)
pub fn true_force<T: Trig>(env: &Env3, q: &[f64], surf: f64) -> f64 {
    env.k * pymax(0.0, surf - tip::<T>(env, q)[2])
}
