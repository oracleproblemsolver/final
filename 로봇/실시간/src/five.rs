// [초보 안내] 5계(크래클까지) 층을 실시간 감시기에 끼우는 부분 — 파이썬 안전틀5(오계안전틀)의 두 곳을 그대로 옮겼다.
//   P5 구동 확인: 지난 주기에 관절이 옮겨 간 양을 '계단 속도 × h' 대신 이동평균 구동기의 정확한 응답으로 (rt_check5::past_disp)
//      — 그러려면 장치가 낸 v_ref 표본(역사)을 적용한 명령의 제동 사슬로 되살려 둔다 (파이썬 _역사추가 와 같은 규칙)
//   P9 결정: 두 채널 — A = C 커널5 (sk5_decide, 표 없는 닫힌 식) · B = Rust rt_check5::decide — 이 같아야 보낸다 (다르면 계산불일치)
// 나머지 판정 순서(검문·채널·값튐·힘·끝·타코 적분·명령 적분·래치)는 frame.rs 의 공간 틀 그대로다.
//! 5계 감시: 역사(v_ref 표본) · 지난이동 · 두 채널 결정
use crate::model3::Sphere;
use std::collections::VecDeque;

// 결정을 다시 시도하는 이분법 반복 수 (파이썬 모델5.결정 기본값)
pub const ITERS: i32 = 10;

// Five: 5계 설정과 상태 (환경, C 커널5 입력 배열, 장치 v_ref 표본 역사)
#[derive(Clone)]
pub struct Five {
    pub env: rt_check5::Env,
    pub envv: Vec<f64>,
    pub hist: VecDeque<(f64, Vec<f64>)>,
    cap: usize,
}

impl Five {
    // 배열(16 + 10n + 5 칸)에서 만들기
    pub fn from_array(envv: &[f64], n: usize) -> Option<Five> {
        let env = rt_check5::Env::from_array(envv, n)?;
        let cap = env.history_len() + 64;
        Some(Five { env, envv: envv.to_vec(), hist: VecDeque::new(), cap })
    }

    // 표본들 (시각 없이 값만, 오래된 것부터)
    pub fn samples(&self) -> Vec<Vec<f64>> {
        self.hist.iter().map(|(_, v)| v.clone()).collect()
    }

    // record: 장치 표본을 채우고 지난 '걸음' 주기 동안 옮겨 간 양을 돌려준다
    //   지난 표본 뒤 장치가 낸 표본 = 적용한 명령 cmd 를 first, …, k 번 제동한 사슬 (사슬이 일찍 0 이 되면 그 뒤는 0)
    pub fn record(&mut self, t: f64, cmd: &[f64], first: i64, k: i64, exec: &[f64]) -> Vec<f64> {
        let h = self.env.h;
        let steps = match self.hist.back() {
            Some((lt, _)) => ((t - lt) / h).round().max(1.0) as usize,
            None => 1,
        };
        let mut chain: Vec<Vec<f64>> = Vec::new();
        let mut v = cmd.to_vec();
        for i in 0..=k {
            if i >= first {
                chain.push(v.clone());
            }
            v = rt_check5::brake(&self.env, &v);
        }
        if chain.is_empty() {
            chain.push(exec.to_vec());
        }
        let last = chain.len() - 1;
        chain[last] = exec.to_vec();
        if chain.len() < steps {
            let pad = steps - chain.len();
            if rt_check5::maxabs(&chain[chain.len() - 1]) == 0.0 {
                let z = chain[chain.len() - 1].clone();
                chain.extend(std::iter::repeat_n(z, pad));
            } else {
                let f = chain[0].clone();
                let mut front: Vec<Vec<f64>> = std::iter::repeat_n(f, pad).collect();
                front.extend(chain);
                chain = front;
            }
        }
        let new = &chain[chain.len() - steps..];
        let t0 = t - (steps as f64 - 1.0) * h;
        for (i, x) in new.iter().enumerate() {
            self.hist.push_back((t0 + i as f64 * h, x.clone()));
        }
        while self.hist.len() > self.cap {
            self.hist.pop_front();
        }
        rt_check5::past_disp(&self.env, &self.samples(), steps)
    }
}

// C 커널5 결정 (build.rs 가 링크한다)
extern "C" {
    fn sk5_decide(
        ea: *const f64, elen: i32, n: i32, q: *const f64, hist: *const f64, h: i32, cmd: *const f64, margin: f64,
        sph: *const f64, ns: i32, iters: i32, s_out: *mut f64, v_out: *mut f64, flags: *mut i32,
    ) -> i32;
}

// decide_both5: A = C 커널5, B = Rust rt_check5 — 배율·인증·속도가 같아야 (속도는 반올림 몫 1e−12 안)
pub fn decide_both5(f5: &Five, q: &[f64], cmd: &[f64], d: f64, spheres: &[Sphere]) -> Result<(f64, Vec<f64>, bool), ()> {
    let n = f5.env.n;
    let samples = f5.samples();
    if samples.is_empty() {
        return Err(());
    }
    let flat: Vec<f64> = samples.iter().flatten().copied().collect();
    let sph: Vec<f64> = spheres.iter().flat_map(|c| [c.x, c.y, c.z, c.r]).collect();
    let sph_b: Vec<rt_check5::Sphere> = spheres.iter().map(|c| [c.x, c.y, c.z, c.r]).collect();
    let mut s = 0.0;
    let mut v = vec![0.0; n];
    let mut fl = [0i32; 8];
    let sp0 = [0.0f64];
    // SAFETY: 모든 포인터는 길이가 맞는 살아 있는 버퍼 (n·H·ns 를 함께 넘김), C 는 쓰기를 v·fl·s 에만 한다
    let ra = unsafe {
        sk5_decide(
            f5.envv.as_ptr(), f5.envv.len() as i32, n as i32, q.as_ptr(), flat.as_ptr(), samples.len() as i32, cmd.as_ptr(), d,
            if sph.is_empty() { sp0.as_ptr() } else { sph.as_ptr() }, spheres.len() as i32, ITERS, &mut s, v.as_mut_ptr(),
            fl.as_mut_ptr(),
        )
    };
    let b = rt_check5::decide(&f5.env, q, &samples, cmd, d, &sph_b, ITERS as usize).ok_or(())?;
    if ra < 0 || s != b.s || (ra == 1) != b.certified || v.iter().zip(&b.v).any(|(x, y)| (x - y).abs() > 1e-12 * (1.0 + y.abs())) {
        return Err(());
    }
    Ok((b.s, b.v, b.certified))
}

#[cfg(test)]
mod tests {
    use super::*;

    // 5계 6축 기본 환경 배열 (파이썬 커널5.환경배열(기본환경5(6)) 과 같은 순서) — 황금 파일의 첫 E5 줄에서 읽는다
    fn env5() -> (Vec<f64>, usize) {
        // 회전 관절만 있는 6축 (종류 칸 16..22 이 모두 0) 의 첫 E5 줄
        let text = include_str!("../tests/황금_오계틀_입력.txt");
        for line in text.lines().filter(|l| l.starts_with("E5 ")) {
            let v: Vec<f64> = line.split_whitespace().skip(1).map(|x| x.parse().unwrap()).collect();
            let nenv = v[0] as usize;
            let n = (nenv - 21) / 10;
            let ev = v[1..1 + nenv].to_vec();
            if n == 6 && ev[16..22].iter().all(|k| *k == 0.0) {
                return (ev, n);
            }
        }
        panic!("회전 6축 E5 줄 없음")
    }

    // 정지해 있던 역사 20 칸
    fn rested() -> Five {
        let (ev, n) = env5();
        let mut f = Five::from_array(&ev, n).expect("five");
        for i in 0..20 {
            f.record(i as f64 * f.env.h, &vec![0.0; n], 0, 0, &vec![0.0; n]);
        }
        f
    }

    const Q6: [f64; 6] = [0.0, -0.4, 0.9, 0.3, 0.2, 0.1];

    #[test]
    fn 두_채널은_정상_자세에서_같고_배율_1을_인증한다() {
        let f = rested();
        let (s, v, ok) = decide_both5(&f, &Q6, &[0.1; 6], 0.001, &[]).expect("같음");
        let want = rt_check5::ratelimit(&f.env, &[0.0; 6], &[0.1; 6]);
        assert!(ok && s == 1.0 && v == want);
    }

    #[test]
    fn 배율만_다르면_불일치() {
        // 채널 B 만 관절속도 한계를 아주 낮게 → B 는 배율 0(제동)으로 인증, A 는 1 — 인증은 같고 배율만 다르다
        let mut f = rested();
        f.env.vmax = 1e-6;
        let b = rt_check5::decide(&f.env, &Q6, &f.samples(), &[0.1; 6], 0.001, &[], 10).expect("b");
        assert!(b.certified && b.s == 0.0);
        assert!(decide_both5(&f, &Q6, &[0.1; 6], 0.001, &[]).is_err());
    }

    #[test]
    fn 속도만_조금_다르면_불일치() {
        // 채널 B 만 가속 한계를 아주 조금 바꿈 → 배율·인증은 같고 속도가 1e−12 넘게 다르다
        let mut f = rested();
        f.env.amax *= 1.0 + 1e-9;
        let b = rt_check5::decide(&f.env, &Q6, &f.samples(), &[100.0; 6], 0.001, &[], 10).expect("b");
        let mut g = rested();
        let a = decide_both5(&g, &Q6, &[100.0; 6], 0.001, &[]).expect("a");
        assert!(b.certified == a.2 && b.s == a.0);
        assert!(decide_both5(&f, &Q6, &[100.0; 6], 0.001, &[]).is_err());
        // 반올림 몫(1e−13) 만큼만 다르면 같은 것으로 본다
        g.env.amax *= 1.0 + 1e-14;
        assert!(decide_both5(&g, &Q6, &[100.0; 6], 0.001, &[]).is_ok());
    }

    #[test]
    fn 사슬이_일찍_0이_되면_뒤를_0으로_채운다() {
        let (ev, n) = env5();
        let mut f = Five::from_array(&ev, n).expect("five");
        // 아주 작은 명령: 한 번 제동하면 0 — 5 주기 끊긴 사이 사슬은 [명령, 0] 뿐
        let small = vec![1e-4; n];
        f.record(0.0, &small, 0, 0, &small);
        f.record(5.0 * f.env.h, &small, 1, 1, &vec![0.0; n]);
        assert_eq!(f.hist.len(), 6);
        assert_eq!(f.hist[1].1, vec![0.0; n]);
        assert!(f.hist.iter().skip(1).all(|(_, v)| rt_check5::maxabs(v) == 0.0));
        let mut g = Five::from_array(&ev, n).expect("five");
        g.record(0.0, &small, 0, 0, &small);
        g.record(5.0 * g.env.h, &small, 0, 1, &vec![0.0; n]);
        assert_eq!(g.hist[1].1, small, "새로 센 첫 칸은 명령 그대로");
        assert!(g.hist.iter().skip(2).all(|(_, v)| rt_check5::maxabs(v) == 0.0));
        assert!((g.hist[5].0 - 5.0 * g.env.h).abs() < 1e-15);
    }

    #[test]
    fn 역사는_제동사슬로_채우고_길이를_넘지_않는다() {
        let (ev, n) = env5();
        let mut f = Five::from_array(&ev, n).expect("five");
        let cmd = vec![0.3; n];
        // 첫 표본: 걸음 1, 그대로
        let d = f.record(0.0, &cmd, 0, 0, &cmd);
        assert_eq!(f.hist.len(), 1);
        assert!(d.iter().all(|x| *x > 0.0));
        // 3 주기 끊긴 뒤: 같은 명령 1..3 번 제동한 사슬이 들어온다
        let b1 = rt_check5::brake(&f.env, &cmd);
        let b2 = rt_check5::brake(&f.env, &b1);
        let b3 = rt_check5::brake(&f.env, &b2);
        f.record(3.0 * f.env.h, &cmd, 1, 3, &b3);
        assert_eq!(f.hist.len(), 4);
        assert_eq!(f.hist[1].1, b1);
        assert_eq!(f.hist[3].1, b3);
        for i in 0..200 {
            f.record((4 + i) as f64 * f.env.h, &[0.0; 12][..n], 0, 0, &[0.0; 12][..n]);
        }
        assert_eq!(f.hist.len(), f.env.history_len() + 64);
    }

    #[test]
    fn 끊긴_뒤_새_명령이면_앞을_첫_값으로_채운다() {
        let (ev, n) = env5();
        let mut f = Five::from_array(&ev, n).expect("five");
        let cmd = vec![0.2; n];
        f.record(0.0, &cmd, 0, 0, &cmd);
        // 3 주기 끊긴 사이 새 명령(번호가 바뀜, k = 0): 사슬은 [새 명령] 하나뿐 → 앞 두 칸은 그 값으로
        let new = vec![0.25; n];
        f.record(3.0 * f.env.h, &new, 0, 0, &new);
        assert_eq!(f.hist.len(), 4);
        assert_eq!(f.hist[1].1, new);
        assert_eq!(f.hist[2].1, new);
        assert!((f.hist[1].0 - f.env.h).abs() < 1e-15);
        assert!((f.hist[3].0 - 3.0 * f.env.h).abs() < 1e-15);
    }

    #[test]
    fn 두_채널이_다르면_결정하지_않는다() {
        // 채널 A(C) 의 입력 배열만 망가뜨려(길이 하나 모자람 → C 가 입력 오류 −1) 일부러 어긋나게 한다
        let (ev, n) = env5();
        let mut f = Five::from_array(&ev, n).expect("five");
        for i in 0..20 {
            f.record(i as f64 * f.env.h, &vec![0.0; n], 0, 0, &vec![0.0; n]);
        }
        let q = vec![0.0, -0.4, 0.9, 0.3, 0.2, 0.1, 0.0][..n].to_vec();
        let cmd = vec![0.1; n];
        let ok = decide_both5(&f, &q, &cmd, 0.001, &[]);
        assert!(ok.is_ok());
        f.envv.pop();
        assert!(decide_both5(&f, &q, &cmd, 0.001, &[]).is_err());
    }

    #[test]
    fn 빈_역사로는_결정하지_않는다() {
        let (ev, n) = env5();
        let f = Five::from_array(&ev, n).expect("five");
        assert!(decide_both5(&f, &vec![0.0; n], &vec![0.0; n], 0.001, &[]).is_err());
    }
}
