// [초보 안내] rt_monitor — Rust 로 짠 실시간 감시기 프로그램의 시작 파일. 장치(장치.c)가 UDP 로 보내는 센서 패킷을 받아
// frame.rs 의 판정 틀로 안전 판정을 하고, 명령 패킷(속도 또는 제동)을 돌려보낸다. 조작 콘솔의 OP 패킷(비상정지·해제·목표)도 따로 받는다.
// 시험용 모드(trace·frame·trig)로 실행하면 표준입력으로 시험 줄을 받아 파이썬 명세와 비교할 결과를 출력한다.
//! rt_monitor — 2계 안전 계층의 실시간 감시기 (std 만).
//!
//! 구성
//!   · frame.rs: 로봇/고차/안전틀2.py 의 판정 흐름 전체 이식 (검문·구동·명령 적분·상태·타코 구간·재원점·래치·결정)
//!     → 로봇_실시간_틀비교.py 가 파이썬 틀과 주기마다 비트 단위로 비교한다
//!   · 결정: 채널 A = C 커널2 (FFI, libm), 채널 B = 자체 삼각함수 (trig.rs). 결정·교차 가능표가 같아야 인증
//!   · 패턴: 끝비례제어 (이득 2.0), 선택 — 접촉감속2 (--contact), 금지원 (--circle x,y,r 여러 번)
//!   · 주기: 장치 패킷이 오면 바로 판정(사건 구동) + 1.5 주기 감시견, 처리 시간이 반 주기를 넘으면 마감넘김, mlockall 시도
//!   · 인증: HMAC-SHA256 (장치.c 와 같은 프로토콜). 장치는 패킷마다 적용한 명령의 seq 를 밝힌다
//!
//! 사용
//!   rt_monitor --port P --device H:Q --key HEX64 --env ... --q0 ... --target x,y [--tip-tol T] [--contact]
//!              [--circle x,y,r]... [--force-resid F] [--cum-limit C] [--op-port P --op-key HEX64] [--cycles N] [--out 요약.json]
//!   rt_monitor trace     표준입력: 결정 시험 줄 → 표준출력 (모델2 와 비교)
//!   rt_monitor frame     표준입력: 틀 시험 줄 (E/O/R/S/P/K/B) → 표준출력 (안전틀2 와 비교)
//!   rt_monitor trig      표준입력: x → 자체 sin·cos (로봇_구간검증 이 엄밀한 구간과 비교)

// 의도된 허용 (이유를 적는다):
//  excessive_precision  — fdlibm 다항식 계수를 원 문헌 자릿수 그대로 둔다 (반올림하면 출처와 대조가 어려움)
//  needless_range_loop  — 명세(Python)의 첨자 꼴을 그대로 옮겨 비트 단위 대조를 쉽게 한다
//  neg_cmp_op_on_partial_ord — `!(a <= b)` 는 NaN 을 '실패' 로 보내려는 의도 (partial_cmp 로 바꾸면 뜻이 흐려짐)
// clippy(Rust 검사 도구)의 몇몇 경고를 위 이유로 끈다
#![allow(clippy::excessive_precision, clippy::needless_range_loop, clippy::neg_cmp_op_on_partial_ord)]

// 이 프로그램을 이루는 모듈들 (각각 같은 이름의 .rs 파일)
mod five;
mod frame;
mod model;
mod model3;
mod sha;
mod trig;

// 판정 틀의 타입들
use frame::{Config, Frame, Origin, Pkt, Res};
// 모델 타입들
use model::{Circle, Env, Libm};
// [초보 안내] 공간 팔 설정
use frame::Space3;
use model3::Sphere;
// 명령줄 인자
use std::env;
// 입출력
use std::io::{self, BufRead, Write};
// UDP 소켓
use std::net::UdpSocket;
// 시간 길이
use std::time::Duration;

// C 표준 라이브러리 함수 선언: 메모리 고정(mlockall), 시계 읽기
extern "C" {
    fn mlockall(flags: i32) -> i32;
    fn clock_gettime(clk: i32, ts: *mut Timespec) -> i32;
}

// repr(C): C 와 같은 메모리 배치로 (C 함수에 넘기려고)
#[repr(C)]
// Timespec: 초와 나노초
struct Timespec {
    tv_sec: i64,
    tv_nsec: i64,
}

// 패킷 종류 표시 (장치.c 와 같은 값)
const MAG_SENS: u32 = 0x4E53_3253;
const MAG_HOME: u32 = 0x4D48_3253;
const MAG_CMD: u32 = 0x4D43_3253;
const MAG_OP: u32 = 0x504F_3253;
const MAG_BYE: u32 = 0x5942_3253;
// 단조 시계 번호
const CLOCK_MONOTONIC: i32 = 1;

// fail: 오류 메시지를 찍고 종료 (-> ! = 돌아오지 않는 함수)
fn fail(msg: &str) -> ! {
    eprintln!("rt_monitor: {}", msg);
    std::process::exit(2);
}

// now_ns: 지금 시각 (나노초)
fn now_ns() -> i128 {
    let mut ts = Timespec { tv_sec: 0, tv_nsec: 0 };
    // unsafe: C 함수 호출
    unsafe { clock_gettime(CLOCK_MONOTONIC, &mut ts) };
    // 초 × 10^9 + 나노초
    ts.tv_sec as i128 * 1_000_000_000 + ts.tv_nsec as i128
}

// 아래는 패킷 읽기·만들기
// ───────────────────────── 패킷 ─────────────────────────

// Sens: 센서 패킷 내용
struct Sens {
    seq: u64,
    t: f64,
    qa: Vec<f64>,
    qb: Vec<f64>,
    f: f64,
    tach: Vec<f64>,
    exec: Vec<f64>,
    applied: u64,
}

// rd_f64: 바이트 배열 o 위치에서 리틀 엔디언 실수 하나 읽기
fn rd_f64(b: &[u8], o: usize) -> f64 {
    f64::from_le_bytes(b[o..o + 8].try_into().unwrap())
}

// parse: 꼬리표(HMAC)를 확인하고 (종류, 몸, 순번) 을 돌려준다. 틀리면 None
/// 꼬리표를 확인하고 (마법, 본문, seq) 를 돌려준다
fn parse(key: &[u8], d: &[u8], n: usize) -> Option<(u32, Vec<u8>, u64)> {
    // 너무 짧으면 버림
    if d.len() < 48 {
        return None;
    }
    // 꼬리표를 뺀 몸
    let body = &d[..d.len() - 32];
    // 꼬리표가 다르면 버림 (위조·변조)
    if !sha::eq(&sha::hmac(key, body), &d[d.len() - 32..]) {
        return None;
    }
    // 종류
    let mag = u32::from_le_bytes(d[0..4].try_into().unwrap());
    // 관절 수
    let nn = u32::from_le_bytes(d[4..8].try_into().unwrap()) as usize;
    // 순번
    let seq = u64::from_le_bytes(d[8..16].try_into().unwrap());
    // 관절 수가 다르면 버림
    if nn != n {
        return None;
    }
    // 통과
    Some((mag, body.to_vec(), seq))
}

// sens: 센서 패킷 몸을 해석
fn sens(body: &[u8], n: usize) -> Option<Sens> {
    // 길이가 틀리면 버림
    if body.len() != 16 + 8 + 8 * (4 * n + 1) + 4 {
        return None;
    }
    // 순번
    let seq = u64::from_le_bytes(body[8..16].try_into().unwrap());
    // 시각
    let t = rd_f64(body, 16);
    // 읽는 위치
    let mut o = 24;
    // take(k): 실수 k 개를 읽고 위치를 옮기는 작은 함수(클로저)
    let mut take = |k: usize| -> Vec<f64> {
        let v = (0..k).map(|i| rd_f64(body, o + 8 * i)).collect();
        o += 8 * k;
        v
    };
    // 엔코더 A
    let qa = take(n);
    // 엔코더 B
    let qb = take(n);
    // 힘
    let f = take(1)[0];
    // 타코
    let tach = take(n);
    // 설정 속도
    let exec = take(n);
    // 모두 유한한가
    let finite = qa.iter().chain(&qb).chain(&tach).chain(&exec).all(|x| x.is_finite()) && f.is_finite() && t.is_finite();
    // 아니면 버림
    if !finite {
        return None;
    }
    // 적용 명령 번호
    let applied = u32::from_le_bytes(body[o..o + 4].try_into().unwrap()) as u64;
    // 결과
    Some(Sens { seq, t, qa, qb, f, tach, exec, applied })
}

// cmd_packet: 명령 패킷 만들기 (v 가 None 이면 제동 신호)
fn cmd_packet(key: &[u8], n: usize, seq: u64, v: Option<&[f64]>) -> Vec<u8> {
    // 바이트 버퍼
    let mut b = Vec::new();
    // 종류 표시
    b.extend_from_slice(&MAG_CMD.to_le_bytes());
    // 관절 수
    b.extend_from_slice(&(n as u32).to_le_bytes());
    // 순번 (받은 센서 패킷의 순번 — 장치가 짝을 맞춘다)
    b.extend_from_slice(&seq.to_le_bytes());
    // 종류 (1 속도, 0 제동)
    b.extend_from_slice(&(if v.is_some() { 1u32 } else { 0u32 }).to_le_bytes());
    // 속도들 (제동이면 0)
    match v {
        Some(v) => v.iter().for_each(|x| b.extend_from_slice(&x.to_le_bytes())),
        None => (0..n).for_each(|_| b.extend_from_slice(&0f64.to_le_bytes())),
    }
    // 꼬리표
    let t = sha::hmac(key, &b);
    // 붙이기
    b.extend_from_slice(&t);
    // 패킷
    b
}

// 아래는 시험 모드 (파이썬 명세와 비교)
// ───────────────────────── 시험 모드 (파이썬 명세와 비교) ─────────────────────────

// trace_mode: 결정 시험 줄을 읽어 Rust 모델(Libm)의 결정을 출력 — 파이썬 모델2.결정 과 비교
fn trace_mode() {
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut out = stdout.lock();
    // 줄마다
    for line in stdin.lock().lines() {
        let line = line.unwrap();
        // 숫자들
        let v: Vec<f64> = line.split_whitespace().map(|x| x.parse().unwrap()).collect();
        // 환경 길이
        let nenv = v[0] as usize;
        // 환경 배열
        let envv = v[1..1 + nenv].to_vec();
        // 환경
        let env = Env::from_array(&envv).expect("환경");
        // 관절 수
        let n = env.n();
        // 읽는 위치
        let mut p = 1 + nenv;
        // 관절각
        let q = v[p..p + n].to_vec();
        p += n;
        // 앞 속도
        let vp = v[p..p + n].to_vec();
        p += n;
        // 명령
        let cmd = v[p..p + n].to_vec();
        p += n;
        // δ
        let delta = v[p];
        p += 1;
        // 원 개수
        let nc = v[p] as usize;
        p += 1;
        // 원들
        let circles: Vec<Circle> = (0..nc).map(|j| Circle { x: v[p + 3 * j], y: v[p + 3 * j + 1], r: v[p + 3 * j + 2] }).collect();
        // 결정
        let d = model::decide::<Libm>(&env, &q, &vp, &cmd, delta, &circles);
        // 가능표
        let t = d.table;
        // 배율 (17 자리 과학 표기)
        let mut s = format!("{:.17e}", d.s);
        // 속도들
        for x in &d.v {
            s += &format!(" {:.17e}", x);
        }
        // 가능표 (0/1 글자)
        s += &format!(" {}", t.iter().map(|b| if *b { "1" } else { "0" }).collect::<String>());
        // 한 줄 출력
        writeln!(out, "{}", s).unwrap();
    }
}

// 아래는 틀 비교 모드 — 시험 줄의 머리 글자: E 새 에피소드, O 원점, R 해제, S 비상정지, K 떠 두기, B 되돌리기, P 패킷
// ───────────────────────── 틀 비교 모드 ─────────────────────────
//  E nenv env… gain contact tiptol nc (x y r)…   새 에피소드
//  O t q… tach…                                    원점 사건
//  R / S                                           해제 / 비상정지
//  K / B                                           틀 떠 두기 / 떠 둔 틀로 돌아가기 (경계 탐침)
//  P t qa… qb… f tach… exec… tipflag [x y] applied(−1 = 없음) tgtflag [x y]
//  출력 (P 마다): 유형 항목 [v…] — 안전명령이면 "안전명령 - v…"

// frame_mode: 표준입력 전체를 읽어 run_frame 으로 판정하고 결과 줄을 출력
fn frame_mode() {
    let mut input = String::new();
    io::Read::read_to_string(&mut io::stdin(), &mut input).expect("표준입력");
    let stdout = io::stdout();
    let mut out = stdout.lock();
    for l in run_frame(&input) {
        writeln!(out, "{}", l).unwrap();
    }
}

// run_frame: 틀 시험 줄들을 판정해 결과 줄 목록을 돌려준다
/// 틀 시험 줄들을 판정해 결과 줄들을 돌려준다 (frame 모드와 cargo test 의 황금 비교가 같이 쓴다)
fn run_frame(input: &str) -> Vec<String> {
    // 결과 줄들
    let mut res = Vec::new();
    // 판정 틀
    let mut fr: Option<Frame> = None;
    // 패킷 번호
    let mut count = 0u64;
    // 떠 둔 틀
    let mut saved: Option<(Frame, u64)> = None;   // K: 지금 틀을 떠 둔다 · B: 떠 둔 틀로 돌아간다 (경계 탐침용)
    // 줄마다
    for line in input.lines() {
        // 낱말로 나누기
        let mut it = line.split_whitespace();
        // 머리 글자
        let tag = it.next().unwrap_or("");
        // 나머지는 숫자
        let v: Vec<f64> = it.map(|x| x.parse().expect("숫자")).collect();
        // 머리 글자에 따라
        match tag {
            // E: 새 에피소드 (설정)
            "E" => {
                // 환경 길이
                let nenv = v[0] as usize;
                // 환경 배열
                let envv = v[1..1 + nenv].to_vec();
                // 환경
                let env = Env::from_array(&envv).expect("환경");
                // 그 뒤 자리
                let p = 1 + nenv;
                // 원 개수
                let nc = v[p + 3] as usize;
                // 원들
                let circles = (0..nc).map(|j| Circle { x: v[p + 4 + 3 * j], y: v[p + 5 + 3 * j], r: v[p + 6 + 3 * j] }).collect();
                // 판정 틀 새로 만들기
                fr = Some(Frame::new(Config { env, envv, gain: v[p], contact: v[p + 1] != 0.0, circles, tip_tol: v[p + 2],
                                          force_resid: frame::FORCE_RESID, cum_limit: frame::CUM_LIMIT, space: None }));
                // 패킷 번호 초기화
                count = 0;
            }
            // E3: 공간 팔 새 에피소드 — E3 nenv env(16+10n)… gain contact tiptol fresid ns (x y z r)…
            "E3" => {
                let nenv = v[0] as usize;
                let envv = v[1..1 + nenv].to_vec();
                let p = 1 + nenv;
                // 금지구 개수와 구들
                let ns = v[p + 4] as usize;
                let spheres = (0..ns)
                    .map(|j| Sphere { x: v[p + 5 + 4 * j], y: v[p + 6 + 4 * j], z: v[p + 7 + 4 * j], r: v[p + 8 + 4 * j] })
                    .collect();
                // 공간 설정 (관절 공간 칸은 joint_env 로)
                let sp = Space3::from_array(&envv, spheres).expect("공간 환경");
                let env = sp.env.joint_env();
                fr = Some(Frame::new(Config { env, envv, gain: v[p], contact: v[p + 1] != 0.0, circles: vec![], tip_tol: v[p + 2],
                                          force_resid: v[p + 3], cum_limit: frame::CUM_LIMIT, space: Some(sp) }));
                count = 0;
            }
            // E5: 5계 공간 팔 새 에피소드 — E5 nenv env5(16+10n+5)… gain contact tiptol fresid ns (x y z r)…
            //   앞 16+10n 칸은 공간 환경(기하·검사), 뒤 5 칸은 필터 3·최대힘률·최대끝저크 (C 커널5 배열 순서)
            "E5" => {
                let nenv = v[0] as usize;
                let envv5 = v[1..1 + nenv].to_vec();
                let n = (nenv - 21) / 10;
                let envv = envv5[..16 + 10 * n].to_vec();
                let p = 1 + nenv;
                let ns = v[p + 4] as usize;
                let spheres = (0..ns)
                    .map(|j| Sphere { x: v[p + 5 + 4 * j], y: v[p + 6 + 4 * j], z: v[p + 7 + 4 * j], r: v[p + 8 + 4 * j] })
                    .collect();
                let sp = Space3::from_array(&envv, spheres).expect("공간 환경");
                let env = sp.env.joint_env();
                let mut f = Frame::new(Config { env, envv, gain: v[p], contact: v[p + 1] != 0.0, circles: vec![], tip_tol: v[p + 2],
                                                force_resid: v[p + 3], cum_limit: frame::CUM_LIMIT, space: Some(sp) });
                f.five = Some(five::Five::from_array(&envv5, n).expect("5계 환경"));
                fr = Some(f);
                count = 0;
            }
            // O: 원점 사건
            "O" => {
                // 판정 틀
                let f = fr.as_mut().expect("E 먼저");
                // 관절 수
                let n = f.cfg.env.n();
                // 원점 (시각, 자세, 타코)
                f.ev_origin(Origin { t: v[0], q: v[1..1 + n].to_vec(), tach: v[1 + n..1 + 2 * n].to_vec() });
            }
            // R: 해제
            "R" => fr.as_mut().expect("E 먼저").ev_release(),
            // S: 비상정지
            "S" => fr.as_mut().expect("E 먼저").ev_estop(),
            // K: 지금 틀을 떠 둔다
            "K" => saved = Some((fr.clone().expect("E 먼저"), count)),
            // B: 떠 둔 틀로 되돌아간다
            "B" => {
                let (f, c) = saved.clone().expect("K 먼저");
                fr = Some(f);
                count = c;
            }
            // P: 센서 패킷 하나 판정
            "P" => {
                // 판정 틀
                let f = fr.as_mut().expect("E 먼저");
                // 관절 수
                let n = f.cfg.env.n();
                // 끝 좌표 수 (평면 2, 공간 3)
                let dim = f.cfg.dim();
                // 읽는 위치
                let mut o = 0;
                // take(k): 숫자 k 개 꺼내기
                let mut take = |k: usize| {
                    let r = v[o..o + k].to_vec();
                    o += k;
                    r
                };
                // 시각
                let t = take(1)[0];
                // 엔코더 A
                let qa = take(n);
                // 엔코더 B
                let qb = take(n);
                // 힘
                let force = take(1)[0];
                // 타코
                let tach = take(n);
                // 설정 속도
                let exec = take(n);
                // 끝점 추적기 (표시가 0 이 아니면 x, y)
                let tip = if take(1)[0] != 0.0 {
                    Some(take(dim))
                } else {
                    None
                };
                // 적용 번호 (−1 = 없음)
                let ap = take(1)[0];
                // 목표 (표시가 0 이 아니면 x, y)
                let target = if take(1)[0] != 0.0 {
                    Some(take(dim))
                } else {
                    None
                };
                // 패킷 만들기
                let pkt = Pkt { t, qa, qb, f: force, tach, exec, tip, applied: if ap < 0.0 { None } else { Some(ap as u64) } };
                // 이번 주기 전에 이미 래치돼 있었나
                let was_latched = f.latch.is_some();
                // 판정
                match f.step(&pkt, target.as_deref(), count + 1) {
                    // 안전명령이면
                    Res::Cmd { v, .. } => {
                        // 번호 +1
                        count += 1;
                        // 속도들을 글자로 ({:?} = 되살릴 수 있는 정밀 표기)
                        let s: Vec<String> = v.iter().map(|x| format!("{:?}", x)).collect();
                        // "안전명령 - 속도들"
                        res.push(format!("안전명령 - {}", s.join(" ")));
                    }
                    // 실패면
                    Res::Err { kind, item } => match (&f.detail, was_latched || f.latch.is_none() || kind == "계산불일치") {
                        // 새로 래치한 주기에는 육하의 어디서·얼마나를 붙인다 (파이썬 명세와 비교)
                        // 새로 래치한 주기면 육하 정보(관절·값·한계)를 붙인다
                        (Some(d), false) => res.push(format!("{} {} @ {} {:?} {:?}", kind, item, d.joint, d.value, d.limit)),
                        // 아니면 종류와 항목만
                        _ => res.push(format!("{} {}", kind, item)),
                    },
                }
            }
            // 모르는 머리 글자는 무시
            _ => {}
        }
    }
    // 결과 줄들
    res
}

// 아래는 황금(정답) 파일과 비교하는 시험 — 파이썬이 만든 기대 결과와 Rust 결과가 같아야 한다
#[cfg(test)]
mod golden {
    //! 파이썬 안전틀2 · 모델2 에서 만든 황금 열 (tests/황금_*.txt, 로봇_실시간_틀비교.py --황금 이 만든다) 과 비교
    use super::*;
    // same: 두 결과 줄이 같은가 (종류는 글자로, 숫자는 실수로 비교)
    fn same(a: &str, b: &str) -> bool {
        let (ka, va) = a.split_once(" - ").or_else(|| a.split_once(" @ ")).unwrap_or((a, ""));
        let (kb, vb) = b.split_once(" - ").or_else(|| b.split_once(" @ ")).unwrap_or((b, ""));
        let fa: Vec<f64> = va.split_whitespace().map(|x| x.parse().unwrap()).collect();
        let fb: Vec<f64> = vb.split_whitespace().map(|x| x.parse().unwrap()).collect();
        ka == kb && fa == fb
    }
    // near: 5계 비교 — 종류는 글자로, 숫자는 1e−9 상대 오차 안 (지난이동을 다른 방법으로 구해 끝자리 반올림이 다를 수 있음)
    fn near(a: &str, b: &str) -> bool {
        let (ka, va) = a.split_once(" - ").or_else(|| a.split_once(" @ ")).unwrap_or((a, ""));
        let (kb, vb) = b.split_once(" - ").or_else(|| b.split_once(" @ ")).unwrap_or((b, ""));
        let fa: Vec<f64> = va.split_whitespace().map(|x| x.parse().unwrap()).collect();
        let fb: Vec<f64> = vb.split_whitespace().map(|x| x.parse().unwrap()).collect();
        ka == kb && fa.len() == fb.len() && fa.iter().zip(&fb).all(|(x, y)| (x - y).abs() <= 1e-9 * (1.0 + x.abs()))
    }
    #[test]
    // 5계 틀 황금: 파이썬 오계안전틀(안전틀5) 의 기대 결과와 주기마다 같은가 (로봇_실시간_오계틀비교.py --황금)
    fn 오계틀_황금() {
        let input = include_str!("../tests/황금_오계틀_입력.txt");
        let want: Vec<&str> = include_str!("../tests/황금_오계틀_기대.txt").lines().collect();
        let got = run_frame(input);
        assert_eq!(got.len(), want.len());
        for (i, (g, w)) in got.iter().zip(&want).enumerate() {
            assert!(near(g, w), "주기 {i}: Rust {g} / 파이썬 {w}");
        }
        // 결과가 고루 나왔는지 (안전명령 · 제약정지 · 센서고장 이 모두 있어야 시험이 의미 있음)
        for k in ["안전명령", "제약정지", "센서고장"] {
            assert!(want.iter().any(|w| w.starts_with(k)), "{k} 없음");
        }
    }
    #[test]
    // 틀 황금: 파이썬 안전틀2 의 기대 결과와 주기마다 같은가
    fn 틀_황금() {
        let input = include_str!("../tests/황금_틀_입력.txt");
        let want: Vec<&str> = include_str!("../tests/황금_틀_기대.txt").lines().collect();
        let got = run_frame(input);
        assert_eq!(got.len(), want.len());
        for (i, (g, w)) in got.iter().zip(&want).enumerate() {
            assert!(same(g, w), "주기 {}: Rust {} / 파이썬 {}", i, g, w);
        }
    }
    #[test]
    // 공간 틀 황금: 6·7축·직동 팔 에피소드가 파이썬 공간안전틀과 주기마다 같은가 (로봇_실시간_공간틀비교.py --황금)
    fn 공간틀_황금() {
        let input = include_str!("../tests/황금_공간틀_입력.txt");
        let want: Vec<&str> = include_str!("../tests/황금_공간틀_기대.txt").lines().collect();
        let got = run_frame(input);
        assert_eq!(got.len(), want.len());
        for (i, (g, w)) in got.iter().zip(&want).enumerate() {
            assert!(same(g, w), "주기 {}: Rust {} / 파이썬 {}", i, g, w);
        }
    }
    #[test]
    // 공간 결정 황금: 무작위 팔·끝 곁 면·금지구 800 개에서 Rust 모델3 (Libm 비트 같음, Own 1e−12 안) ≡ 파이썬 모델3.결정
    fn 공간결정_황금() {
        let input = include_str!("../tests/황금_공간결정_입력.txt");
        let want: Vec<&str> = include_str!("../tests/황금_공간결정_기대.txt").lines().collect();
        assert_eq!(input.lines().count(), want.len());
        for (i, (line, w)) in input.lines().zip(&want).enumerate() {
            let v: Vec<f64> = line.split_whitespace().map(|x| x.parse().unwrap()).collect();
            let nenv = v[0] as usize;
            let env = model3::Env3::from_array(&v[1..1 + nenv]).unwrap();
            let n = env.n();
            let mut p = 1 + nenv;
            let q = v[p..p + n].to_vec();
            p += n;
            let vp = v[p..p + n].to_vec();
            p += n;
            let cmd = v[p..p + n].to_vec();
            p += n;
            let d = v[p];
            let ns = v[p + 1] as usize;
            let ss: Vec<Sphere> =
                (0..ns).map(|j| Sphere { x: v[p + 2 + 4 * j], y: v[p + 3 + 4 * j], z: v[p + 4 + 4 * j], r: v[p + 5 + 4 * j] }).collect();
            let w: Vec<&str> = w.split_whitespace().collect();
            let wf: Vec<f64> = w[..w.len() - 1].iter().map(|x| x.parse().unwrap()).collect();
            for (name, dd) in [("Libm", model3::decide::<Libm>(&env, &q, &vp, &cmd, d, &ss)), ("Own", model3::decide::<model::Own>(&env, &q, &vp, &cmd, d, &ss))] {
                let mut got = vec![dd.s];
                got.extend(&dd.v);
                let tol = if name == "Libm" { 0.0 } else { 1e-12 };
                assert!(got.iter().zip(&wf).all(|(a, b)| (a - b).abs() <= tol), "{} 공간 결정 {}: {:?} / {:?}", name, i, got, wf);
                if name == "Libm" {
                    let t: String = dd.table.iter().map(|b| if *b { '1' } else { '0' }).collect();
                    assert_eq!(t, w[w.len() - 1], "공간 가능표 {}", i);
                }
            }
        }
    }
    #[test]
    // 공간 술어 문턱 황금: 면·구 '멀어짐' 술어가 참인 가장 큰 σ 와 그 바로 다음 σ 에서 파이썬과 같은가
    fn 공간술어_황금() {
        for (i, line) in include_str!("../tests/황금_공간술어.txt").lines().enumerate() {
            let w: Vec<&str> = line.split_whitespace().collect();
            let v: Vec<f64> = w[..w.len() - 1].iter().map(|x| x.parse().unwrap()).collect();
            let nenv = v[0] as usize;
            let env = model3::Env3::from_array(&v[1..1 + nenv]).unwrap();
            let n = env.n();
            let p = 1 + nenv;
            let q = &v[p..p + n];
            let vv = &v[p + n..p + 2 * n];
            let (d, sig, kind) = (v[p + 2 * n], v[p + 2 * n + 1], v[p + 2 * n + 2]);
            let m = &v[p + 2 * n + 3..p + 2 * n + 7];
            let got = if kind == 1.0 {
                model3::sphere_ok::<Libm>(&env, q, vv, d, sig, &Sphere { x: m[0], y: m[1], z: m[2], r: m[3] })
            } else {
                model3::face::<Libm>(&env, q, vv, d, sig, model3::Wall { c: m[0] as usize, lower: m[1] == 1.0, lim: m[2] })
            };
            assert_eq!(got, w[w.len() - 1] == "1", "공간 술어 {}", i);
        }
    }
    #[test]
    // 공간 환경 배열 형식: 길이·유한·종류(0·1)·단위 축이 틀리면 거부
    fn 공간_환경_형식() {
        let input = include_str!("../tests/황금_공간결정_입력.txt");
        let v: Vec<f64> = input.lines().next().unwrap().split_whitespace().map(|x| x.parse().unwrap()).collect();
        let good = v[1..1 + v[0] as usize].to_vec();
        assert!(model3::Env3::from_array(&good).is_some());
        let n = (good.len() - 16) / 10;
        // 길이 틀림
        assert!(model3::Env3::from_array(&good[..good.len() - 1]).is_none());
        assert!(model3::Env3::from_array(&good[..20]).is_none());
        // 관절 0 개 (16 칸) 는 거부, 1 개 (26 칸) 와 8 개 는 받고, 9 개 는 거부 — 나머지 칸은 모두 맞는 값으로
        let make = |n: usize| {
            let mut a = good[..16].to_vec();
            a.extend(vec![0.0; n]);                              // 종류: 회전
            for _ in 0..n {
                a.extend([0.0, 0.0, 1.0]);                       // 축 z
            }
            for _ in 0..n {
                a.extend([0.1, 0.0, 0.0]);                       // 링크
            }
            a.extend(vec![0.1; n]);                              // L
            a.extend(vec![-1.0; n]);                             // 하한
            a.extend(vec![1.0; n]);                              // 상한
            a
        };
        assert!(model3::Env3::from_array(&make(0)).is_none());
        assert!(model3::Env3::from_array(&make(1)).is_some());
        assert!(model3::Env3::from_array(&make(8)).is_some());
        assert!(model3::Env3::from_array(&make(9)).is_none());
        // NaN
        let mut b = good.clone();
        b[0] = f64::NAN;
        assert!(model3::Env3::from_array(&b).is_none());
        // 종류 2
        let mut b = good.clone();
        b[16] = 2.0;
        assert!(model3::Env3::from_array(&b).is_none());
        // 단위가 아닌 축
        let mut b = good.clone();
        b[16 + n] += 0.1;
        assert!(model3::Env3::from_array(&b).is_none());
    }
    #[test]
    // 원 술어 황금: 금지 원 판정이 파이썬과 같은가
    fn 원_술어_황금() {
        for (i, line) in include_str!("../tests/황금_원.txt").lines().enumerate() {
            let w: Vec<&str> = line.split_whitespace().collect();
            let v: Vec<f64> = w[..w.len() - 1].iter().map(|x| x.parse().unwrap()).collect();
            let nenv = v[0] as usize;
            let env = Env::from_array(&v[1..1 + nenv]).unwrap();
            let n = env.n();
            let p = 1 + nenv;
            let q = &v[p..p + n];
            let vv = &v[p + n..p + 2 * n];
            let (d, sig) = (v[p + 2 * n], v[p + 2 * n + 1]);
            let c = Circle { x: v[p + 2 * n + 2], y: v[p + 2 * n + 3], r: v[p + 2 * n + 4] };
            let got = model::circle_ok::<Libm>(&env, q, vv, d, sig, &c);
            assert_eq!(got, w[w.len() - 1] == "1", "원 {}", i);
        }
    }

    #[test]
    // 결정 황금: Libm 채널은 비트까지, 자체 삼각함수 채널은 1e−12 안
    fn 결정_황금() {
        let input = include_str!("../tests/황금_결정_입력.txt");
        let want: Vec<&str> = include_str!("../tests/황금_결정_기대.txt").lines().collect();
        for (i, (line, w)) in input.lines().zip(&want).enumerate() {
            let v: Vec<f64> = line.split_whitespace().map(|x| x.parse().unwrap()).collect();
            let nenv = v[0] as usize;
            let env = Env::from_array(&v[1..1 + nenv]).unwrap();
            let n = env.n();
            let mut p = 1 + nenv;
            let q = v[p..p + n].to_vec();
            p += n;
            let vp = v[p..p + n].to_vec();
            p += n;
            let cmd = v[p..p + n].to_vec();
            p += n;
            let d = v[p];
            let nc = v[p + 1] as usize;
            let cs: Vec<Circle> = (0..nc).map(|j| Circle { x: v[p + 2 + 3 * j], y: v[p + 3 + 3 * j], r: v[p + 4 + 3 * j] }).collect();
            for (name, dd) in [("Libm", model::decide::<Libm>(&env, &q, &vp, &cmd, d, &cs)), ("Own", model::decide::<model::Own>(&env, &q, &vp, &cmd, d, &cs))] {
                let t: String = dd.table.iter().map(|b| if *b { '1' } else { '0' }).collect();
                let mut got = vec![dd.s];
                got.extend(&dd.v);
                let w: Vec<&str> = w.split_whitespace().collect();
                let wf: Vec<f64> = w[..w.len() - 1].iter().map(|x| x.parse().unwrap()).collect();
                let tol = if name == "Libm" { 0.0 } else { 1e-12 };
                assert!(got.iter().zip(&wf).all(|(a, b)| (a - b).abs() <= tol), "{} 결정 {}: {:?} / {:?}", name, i, got, wf);
                if name == "Libm" {
                    assert_eq!(t, w[w.len() - 1], "가능표 {}", i);
                }
            }
        }
    }
}

// 아래는 실제 실행 (감시기)
// ───────────────────────── 실행 ─────────────────────────

// list: "1,2,3" → 실수 목록
fn list(s: &str) -> Vec<f64> {
    s.split(',').map(|x| x.parse().unwrap_or_else(|_| fail("숫자 목록"))).collect()
}

// main: 프로그램 시작점
fn main() {
    // 명령줄 인자들
    let a: Vec<String> = env::args().collect();
    // 첫 인자가 시험 모드 이름이면
    match a.get(1).map(|s| s.as_str()) {
        // trace 모드
        Some("trace") => return trace_mode(),
        // frame 모드
        Some("frame") => return frame_mode(),
        // trig 모드: x 마다 자체 sin·cos 출력
        Some("trig") => {
            // 표준입력의 x 마다 채널 B 의 자체 sin·cos (구간 검증용)
            let stdin = io::stdin();
            let stdout = io::stdout();
            let mut out = stdout.lock();
            for l in stdin.lock().lines() {
                let x: f64 = l.unwrap().trim().parse().expect("x");
                writeln!(out, "{:?} {:?}", trig::sin(x), trig::cos(x)).unwrap();
            }
            return;
        }
        // 아니면 감시기로 실행
        _ => {}
    }
    // arg(k): '--k 값' 에서 값 꺼내기
    let arg = |k: &str| a.iter().position(|x| x == k).and_then(|i| a.get(i + 1)).cloned();
    // 내 포트
    let port: u16 = arg("--port").and_then(|s| s.parse().ok()).unwrap_or_else(|| fail("--port"));
    // 장치 주소
    let dev = arg("--device").unwrap_or_else(|| fail("--device host:port"));
    // 링크 열쇠 (16진)
    let key_hex = arg("--key").unwrap_or_else(|| fail("--key"));
    // 환경 배열
    let envv = list(&arg("--env").unwrap_or_else(|| fail("--env")));
    // 시작 자세
    let q0 = list(&arg("--q0").unwrap_or_else(|| fail("--q0")));
    // 목표 (조작 채널로 바뀔 수 있어 mut)
    let mut target = list(&arg("--target").unwrap_or_else(|| fail("--target x,y")));
    // 주기 수
    let cycles: u64 = arg("--cycles").and_then(|s| s.parse().ok()).unwrap_or(600);
    // 끝 허용
    let tip_tol: f64 = arg("--tip-tol").and_then(|s| s.parse().ok()).unwrap_or(0.004);
    // 요약 파일 경로
    let out_path = arg("--out");
    // 금지 원들 (--circle 여러 번)
    let circles: Vec<Circle> = a
        .iter()
        .enumerate()
        .filter(|(_, x)| *x == "--circle")
        .map(|(i, _)| {
            let c = list(a.get(i + 1).unwrap_or_else(|| fail("--circle x,y,r")));
            Circle { x: c[0], y: c[1], r: c[2] }
        })
        .collect();
    // [초보 안내] --spatial 이면 공간 팔: --env 는 16 + 10n 칸, 금지구는 --sphere x,y,z,r (여러 번)
    let spatial = a.iter().any(|x| x == "--spatial");
    let spheres: Vec<Sphere> = a
        .iter()
        .enumerate()
        .filter(|(_, x)| *x == "--sphere")
        .map(|(i, _)| {
            let c = list(a.get(i + 1).unwrap_or_else(|| fail("--sphere x,y,z,r")));
            if c.len() != 4 {
                fail("--sphere x,y,z,r");
            }
            Sphere { x: c[0], y: c[1], z: c[2], r: c[3] }
        })
        .collect();
    // 공간 설정 (평면이면 None)
    let space = if spatial { Some(Space3::from_array(&envv, spheres).unwrap_or_else(|| fail("공간 환경 형식"))) } else { None };
    // 끝 좌표 수
    let dim = if spatial { 3 } else { 2 };
    // 열쇠 길이 검사
    if key_hex.len() != 64 {
        fail("--key 는 16진 64자");
    }
    // 16진 → 바이트
    let key: Vec<u8> = (0..32).map(|i| u8::from_str_radix(&key_hex[2 * i..2 * i + 2], 16).unwrap()).collect();
    // 환경
    let env_m = match &space {
        // 공간이면 관절 공간 칸만 뽑은 환경
        Some(sp) => sp.env.joint_env(),
        None => Env::from_array(&envv).unwrap_or_else(|| fail("환경 형식")),
    };
    // 관절 수
    let n = env_m.n();
    // 길이 검사
    if q0.len() != n || target.len() != dim {
        fail("q0 또는 target 길이");
    }
    // 메모리를 고정해 페이지 교체로 늦어지지 않게 (실패해도 계속)
    let mem_locked = unsafe { mlockall(0x1 | 0x2) } == 0;
    // UDP 소켓 열기
    let sock = UdpSocket::bind(("127.0.0.1", port)).unwrap_or_else(|_| fail("bind"));
    // 장치 주소에 연결
    sock.connect(&dev).unwrap_or_else(|_| fail("connect"));
    // 받기 버퍼
    let mut buf = vec![0u8; 2048];
    // 접촉감속 패턴 여부
    let contact = a.iter().any(|x| x == "--contact");
    // 힘 잔차 허용
    let force_resid: f64 = arg("--force-resid").and_then(|s| s.parse().ok()).unwrap_or(frame::FORCE_RESID);
    // 누적 잔차 한계
    let cum_limit: f64 = arg("--cum-limit").and_then(|s| s.parse().ok()).unwrap_or(frame::CUM_LIMIT);
    // 판정 틀
    let mut frame = Frame::new(Config { env: env_m.clone(), envv: envv.clone(), gain: 2.0, contact, circles, tip_tol, force_resid, cum_limit, space });

    // 원점: 장치가 HOME 패킷을 보내면 순번 0 의 명령(속도 0)으로 응답한다
    // 원점: 장치가 HOME 을 보내고 감시기가 seq 0 의 CMD(속도 0)로 응답
    // home(): HOME 패킷 몸 → 원점
    let home = |body: &[u8]| Origin {
        q: (0..n).map(|i| rd_f64(body, 24 + 8 * i)).collect(),
        tach: (0..n).map(|i| rd_f64(body, 24 + 8 * (n + i))).collect(),
        t: rd_f64(body, 16),
    };
    // 원점 받았는지
    let mut home_ok = false;
    // 최대 500 번 받기
    for _ in 0..500 {
        // 받으면
        if let Ok(len) = sock.recv(&mut buf) {
            // 꼬리표 확인
            if let Some((mag, body, seq)) = parse(&key, &buf[..len], n) {
                // HOME 이고 순번 0 이고 길이가 맞으면
                if mag == MAG_HOME && seq == 0 && body.len() == 24 + 16 * n {
                    // 원점 사건
                    frame.ev_origin(home(&body));
                    // 응답
                    let _ = sock.send(&cmd_packet(&key, n, 0, Some(&vec![0.0; n])));
                    // 성공
                    home_ok = true;
                    break;
                }
            }
        }
    }
    // 원점이 없으면 종료
    if !home_ok {
        fail("원점 응답 없음");
    }

    // 주기 (나노초)
    let period_ns: i128 = (env_m.h * 1e9).round() as i128;
    // 마지막 패킷 도착 시각
    let mut last_arrival = now_ns();
    // 감시견 발동 수, 마지막 순번, 마감 넘김, 놓침, 재원점 수
    let (mut watchdog, mut last_seq, mut overrun, mut missed, mut reorigins) = (0u64, 0u64, 0u64, 0u64, 0u64);
    // 보낸 속도 명령 수, 제동 수
    let (mut sent_vel, mut sent_brake) = (0u64, 0u64);
    // 처리 시간 기록
    let mut lat: Vec<f64> = Vec::with_capacity(cycles as usize);
    // 제동 사유별 횟수 (정렬된 사전)
    let mut reasons: std::collections::BTreeMap<String, u64> = Default::default();
    // 마지막으로 안전명령을 낸 자세
    let mut last_q: Vec<f64> = q0.clone();
    // 사건 구동: 장치 패킷이 오면 바로 판정해 응답. 감시 시한(1.5 주기) 안에 안 오면 감시견이 센다
    // (장치는 응답이 없으면 스스로 비례 제동한다). 장치가 BYE 를 보내거나 seq 가 cycles 에 닿으면 끝.
    // 끝났는지
    let mut done = false;
    // 조작 채널 (세션 보안 파이프라인의 7 단계 '노드 접근'): 관문만 가진 조작 열쇠로 서명된 OP, 순번 단조
    // 조작 열쇠 (있으면 16진 → 바이트)
    let op_key: Option<Vec<u8>> = arg("--op-key").map(|h| {
        if h.len() != 64 {
            fail("--op-key 는 16진 64자");
        }
        (0..32).map(|i| u8::from_str_radix(&h[2 * i..2 * i + 2], 16).unwrap()).collect()
    });
    // 조작 채널 소켓 (있으면 기다리지 않는 모드로)
    let op_sock: Option<UdpSocket> = arg("--op-port").map(|p| {
        let s = UdpSocket::bind(("127.0.0.1", p.parse::<u16>().unwrap_or_else(|_| fail("--op-port")))).unwrap_or_else(|_| fail("op bind"));
        s.set_nonblocking(true).ok();
        s
    });
    // 둘은 함께 줘야 한다
    if op_sock.is_some() != op_key.is_some() {
        fail("--op-port 와 --op-key 는 함께");
    }
    // 마지막으로 받은 조작 순번
    let mut last_op_seq = 0u64;
    // 받은 조작 수, 버린 조작 수
    let (mut op_ok, mut op_bad) = (0u64, 0u64);
    // 끝날 때까지 주기 반복
    while !done && last_seq < cycles {
        // 조작 채널이 있으면
        if let (Some(os), Some(ok)) = (&op_sock, &op_key) {
            // 조작 패킷 버퍼
            let mut ob = [0u8; 256];
            // 쌓인 조작 패킷을 모두 꺼낸다
            while let Ok(len) = os.recv(&mut ob) {
                // 꼬리표 확인 (조작 열쇠로)
                match parse(ok, &ob[..len], n) {
                    // OP 이고 순번이 앞으로 갔으면
                    Some((mag, body, seq)) if mag == MAG_OP && body.len() >= 24 && seq > last_op_seq => {
                        // 순번 기록
                        last_op_seq = seq;
                        // 받은 수 +1
                        op_ok += 1;
                        // 명령 적용
                        op_apply(&mut frame, &body, &mut target);
                    }
                    // 그 밖은 버리고 센다
                    _ => op_bad += 1, // 서명·순번(재생)·형식이 틀린 조작 패킷은 버리고 센다
                }
            }
        }
        // 처리 시작 시각
        let mut t_proc = now_ns();
        // 받은 센서 패킷
        let mut got: Option<Sens> = None;
        // 이번 패킷 마감 = 지난 도착 + 1.5 주기
        let rd_deadline = last_arrival + period_ns * 3 / 2;
        // 마감까지 받기
        loop {
            // 남은 시간
            let left = rd_deadline - now_ns();
            // 지났으면 그만
            if left <= 0 {
                break;
            }
            // 받기 시간 제한
            sock.set_read_timeout(Some(Duration::from_nanos(left as u64))).ok();
            // 받기
            let len = match sock.recv(&mut buf) {
                Ok(len) => len,
                Err(_) => break,
            };
            // 꼬리표가 틀리면 무시하고 다음
            let Some((mag, body, seq)) = parse(&key, &buf[..len], n) else { continue };
            // BYE 면 끝
            if mag == MAG_BYE {
                done = true;
                break;
            }
            // 새 순번의 센서 패킷이면
            if mag == MAG_SENS && seq > last_seq {
                // 해석되면
                if let Some(s) = sens(&body, n) {
                    // 건너뛴 순번 수
                    missed += seq - last_seq - 1;
                    // 순번 기록
                    last_seq = seq;
                    // 처리 시작
                    t_proc = now_ns();
                    // 받음
                    got = Some(s);
                    break;
                }
            // HOME(재원점)이면
            } else if mag == MAG_HOME && seq == 0 && body.len() == 24 + 16 * n {
                // 원점 사건
                frame.ev_origin(home(&body));
                // 재원점 수
                reorigins += 1;
                // 응답
                let _ = sock.send(&cmd_packet(&key, n, 0, Some(&vec![0.0; n])));
            // 조작 채널을 따로 두지 않은 시험이면 링크로 온 OP 도 받는다
            } else if mag == MAG_OP && body.len() >= 24 && seq > last_op_seq && op_sock.is_none() {
                // 조작 채널을 따로 두지 않은 시험(장치가 조작자 역할) 에서만 링크 위의 OP 를 받는다
                last_op_seq = seq;
                op_apply(&mut frame, &body, &mut target);
            }
        }
        // 패킷을 받았나
        let had_packet = got.is_some();
        // 끝났고 패킷이 없으면 반복 끝
        if done && !had_packet {
            break;
        }
        // 받았는지에 따라
        match got {
            // 못 받았으면 감시견 (장치는 스스로 제동)
            None => {
                // 감시견 수
                watchdog += 1;
                // 마감 기준을 한 주기 옮김
                last_arrival += period_ns;
                // 사유 기록
                *reasons.entry("감시견".into()).or_insert(0) += 1;
            }
            // 받았으면
            Some(s) => {
                // 판정 틀 패킷으로
                let pkt = Pkt { t: s.t, qa: s.qa.clone(), qb: s.qb.clone(), f: s.f, tach: s.tach, exec: s.exec, tip: None,
                                applied: Some(s.applied) };
                // 판정
                let r = frame.step(&pkt, Some(&target[..]), s.seq);
                // 결과에 따라 보낼 내용
                let payload = match &r {
                    // 안전명령이면 속도
                    Res::Cmd { v, .. } => {
                        // 속도 명령 수
                        sent_vel += 1;
                        // 자세 기록
                        last_q = s.qa.iter().zip(&s.qb).map(|(a, b)| (a + b) / 2.0).collect();
                        Some(v.as_slice())
                    }
                    // 실패면 제동
                    Res::Err { kind, item } => {
                        // 제동 수
                        sent_brake += 1;
                        // 사유 기록
                        *reasons.entry(format!("{}:{}", kind, item)).or_insert(0) += 1;
                        None
                    }
                };
                // 명령 패킷 보내기 (받은 패킷의 순번으로)
                let _ = sock.send(&cmd_packet(&key, n, s.seq, payload));
                // 끝난 시각
                let t_done = now_ns();
                // 처리 시간 (마이크로초)
                lat.push((t_done - t_proc) as f64 / 1000.0);
                // 반 주기를 넘으면 마감 넘김
                if t_done - t_proc > period_ns / 2 {
                    overrun += 1;
                }
                // 도착 시각 갱신
                last_arrival = t_proc;
            }
        }
        // 감시견이 너무 많으면 끝
        if watchdog > 2 * cycles {
            break;
        }
    }
    // 마지막으로 제동 신호
    let _ = sock.send(&cmd_packet(&key, n, cycles + 1, None));

    // 처리 시간 정렬
    lat.sort_by(|a, b| a.partial_cmp(b).unwrap());
    // 비었으면 0 하나
    if lat.is_empty() {
        lat.push(0.0);
    }
    // pct(p): 백분위 값
    let pct = |p: f64| lat[((lat.len() as f64 - 1.0) * p) as usize];
    // 사유들을 JSON 조각으로
    let rs: Vec<String> = reasons.iter().map(|(k, v)| format!("\"{}\":{}", k, v)).collect();
    // 래치
    let latch = frame.latch.map(|(k, i)| format!("\"{}:{}\"", k, i)).unwrap_or_else(|| "null".into());
    // 육하 정보 (래치가 있을 때)
    let six = match (&frame.latch, &frame.detail) {
        (Some(_), Some(d)) => format!(
            "{{\"누가\":\"{}\",\"무엇을\":\"{}\",\"언제\":{},\"어디서\":\"관절 {}\",\"얼마나\":{{\"값\":{},\"한계\":{},\"비\":{}}},\"왜\":\"{}\"}}",
            d.who, d.what, d.when, d.joint, d.value, d.limit, d.value / d.limit, d.why
        ),
        _ => "null".into(),
    };
    // 요약 JSON
    let json = format!(
        "{{\"패킷없음\":{},\"감시견\":{},\"명령보냄\":{},\"제동보냄\":{},\"계산불일치\":{},\"조작받음\":{},\"조작버림\":{},\"재원점\":{},\"마감넘김\":{},\"메모리잠금\":{},\"처리us\":{{\"p50\":{:.1},\"p99\":{:.1},\"최대\":{:.1}}},\"제동사유\":{{{}}},\"래치\":{},\"육하\":{},\"최종q\":{:?}}}",
        missed, watchdog, sent_vel, sent_brake, frame.mismatch, op_ok, op_bad, reorigins, overrun, mem_locked,
        pct(0.5), pct(0.99), lat.last().copied().unwrap_or(0.0), rs.join(","), latch, six, last_q
    );
    // 출력
    println!("{}", json);
    // 요약 파일 경로가 있으면
    if let Some(p) = out_path {
        // 쓰기
        std::fs::write(p, &json).unwrap_or_else(|_| fail("요약 쓰기"));
    }
}

// op_apply: 조작 명령 적용 — 1 비상정지, 2 해제, 3 목표 바꾸기 (값이 유한하고 범위 안일 때만)
/// 조작 명령 적용: 1 비상정지 · 2 해제 · 3 목표 바꾸기 (유한·범위 안일 때만)
fn op_apply(frame: &mut Frame, body: &[u8], target: &mut [f64]) {
    // 종류 번호
    match u32::from_le_bytes(body[16..20].try_into().unwrap()) {
        // 1 비상정지
        1 => frame.ev_estop(),
        // 2 해제
        2 => frame.ev_release(),
        // 3 목표
        3 if body.len() >= 20 + 8 * target.len() => {
            // 좌표들 (평면 x y, 공간 x y z)
            let c: Vec<f64> = (0..target.len()).map(|i| rd_f64(body, 20 + 8 * i)).collect();
            // 모두 유한하고 범위 안이면
            if c.iter().all(|x| x.is_finite() && x.abs() < 10.0) {
                // 목표 바꾸기
                target.copy_from_slice(&c);
            }
        }
        // 모르는 종류는 무시
        _ => {}
    }
}
