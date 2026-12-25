//! [초보 안내] 황금 파일 시험: 파이썬 명세(모델5)가 낸 답과 Rust 가 낸 답이 같은가.
//! 한 줄 = "문제 ␉ 기대 답". 문제는 rt_check5 프로그램 입력과 같은 꼴 (T: 가능표, D: 결정).
use rt_check5::{decide, table, Env, Sphere};

struct Problem {
    mode: String,
    e: Env,
    q: Vec<f64>,
    hist: Vec<Vec<f64>>,
    v: Vec<f64>,
    margin: f64,
    sph: Vec<Sphere>,
    last: f64,
}

fn parse(line: &str) -> Problem {
    let mut w = line.split_whitespace();
    let mode = w.next().expect("mode").to_string();
    let nums: Vec<f64> = w.map(|x| x.parse().expect("number")).collect();
    let mut i = 0;
    let mut take = |k: usize| -> Vec<f64> {
        let v = nums[i..i + k].to_vec();
        i += k;
        v
    };
    let n = take(1)[0] as usize;
    let elen = take(1)[0] as usize;
    let e = Env::from_array(&take(elen), n).expect("env");
    let q = take(n);
    let h = take(1)[0] as usize;
    let hist = take(h * n).chunks(n).map(|c| c.to_vec()).collect();
    let v = take(n);
    let margin = take(1)[0];
    let ns = take(1)[0] as usize;
    let sph = take(4 * ns).chunks(4).map(|c| [c[0], c[1], c[2], c[3]]).collect();
    let last = take(1)[0];
    Problem { mode, e, q, hist, v, margin, sph, last }
}

#[test]
fn golden_answers_from_python_spec() {
    let text = std::fs::read_to_string(concat!(env!("CARGO_MANIFEST_DIR"), "/tests/golden5.txt")).expect("golden5.txt");
    let mut count = 0;
    for line in text.lines().filter(|l| !l.starts_with('#') && !l.is_empty()) {
        let (prob, want) = line.split_once('\t').expect("tab");
        let p = parse(prob);
        let want: Vec<&str> = want.split_whitespace().collect();
        if p.mode == "T" {
            let t = table(&p.e, &p.q, &p.hist, &p.v, p.margin, &p.sph, p.last).expect("table");
            let got: Vec<&str> = t.flags.iter().map(|b| if *b { "1" } else { "0" }).collect();
            assert_eq!(got, want[..8].to_vec(), "가능표 줄 {count}");
            // 진단 수치: 파이썬 명세와 1e−9 상대 오차 안 (무한대는 같아야)
            assert_eq!(t.diag.len(), want.len() - 8, "진단 수 줄 {count}");
            for (i, (g, w)) in t.diag.iter().zip(&want[8..]).enumerate() {
                let w: f64 = w.parse().expect("diag");
                let ok = if w.is_infinite() { *g == w } else { (g - w).abs() <= 1e-9 * (1.0 + w.abs()) };
                assert!(ok, "줄 {count} 진단 {} ({}): Rust {g} / 파이썬 {w}", i, rt_check5::DIAG[i]);
            }
        } else {
            let d = decide(&p.e, &p.q, &p.hist, &p.v, p.margin, &p.sph, p.last as usize).expect("decide");
            assert_eq!(if d.certified { "1" } else { "0" }, want[0], "인증 줄 {count}");
            let s: f64 = want[1].parse().expect("s");
            assert_eq!(d.s, s, "배율 줄 {count}");
            let got: Vec<&str> = d.flags.iter().map(|b| if *b { "1" } else { "0" }).collect();
            assert_eq!(got, want[2..].to_vec(), "결정 가능표 줄 {count}");
        }
        count += 1;
    }
    assert!(count >= 60, "황금 줄이 너무 적음: {count}");
}
