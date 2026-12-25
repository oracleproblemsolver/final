//! [초보 안내] 세 번째 채널을 파이썬 시험이 부를 수 있게 하는 작은 프로그램.
//! 표준입력 한 줄 = 한 문제 (숫자는 빈칸으로):
//!   T n elen <env…> <q n개> H <hist H·n개> <v1 n개> margin ns <구 4·ns개> tol       → 가능표 + 진단 수치(DIAG)
//!   D n elen <env…> <q n개> H <hist H·n개> <cmd n개> margin ns <구 4·ns개> iters    → 결정
//! 출력 한 줄: T → "flags(0/1 8개) 진단 27개",  D → "certified s v… flags…",  입력 오류 → "ERR"
use rt_check5::{decide, table, Env, Sphere};
use std::io::{self, BufRead, Write};

fn solve(line: &str) -> Option<String> {
    let mut w = line.split_whitespace();
    let mode = w.next()?;
    let nums: Vec<f64> = w.map(|x| x.parse::<f64>()).collect::<Result<_, _>>().ok()?;
    let mut it = nums.into_iter();
    let mut take = |k: usize| -> Option<Vec<f64>> {
        let v: Vec<f64> = it.by_ref().take(k).collect();
        if v.len() == k { Some(v) } else { None }
    };
    let n = take(1)?[0] as usize;
    let elen = take(1)?[0] as usize;
    let e = Env::from_array(&take(elen)?, n)?;
    let q = take(n)?;
    let h = take(1)?[0] as usize;
    let flat = take(h * n)?;
    let hist: Vec<Vec<f64>> = flat.chunks(n).map(|c| c.to_vec()).collect();
    let v = take(n)?;
    let margin = take(1)?[0];
    let ns = take(1)?[0] as usize;
    let sp: Vec<Sphere> = take(4 * ns)?.chunks(4).map(|c| [c[0], c[1], c[2], c[3]]).collect();
    let last = take(1)?[0];
    let bits = |f: &[bool; 8]| f.iter().map(|b| if *b { "1" } else { "0" }).collect::<Vec<_>>().join(" ");
    match mode {
        "T" => {
            let t = table(&e, &q, &hist, &v, margin, &sp, last)?;
            let dg: Vec<String> = t.diag.iter().map(|x| format!("{x:e}")).collect();
            Some(format!("{} {}", bits(&t.flags), dg.join(" ")))
        }
        "D" => {
            let d = decide(&e, &q, &hist, &v, margin, &sp, last as usize)?;
            let vs: Vec<String> = d.v.iter().map(|x| format!("{x:e}")).collect();
            Some(format!("{} {:e} {} {}", u8::from(d.certified), d.s, vs.join(" "), bits(&d.flags)))
        }
        _ => None,
    }
}

fn main() {
    let stdin = io::stdin();
    let mut out = io::stdout().lock();
    for line in stdin.lock().lines() {
        let Ok(line) = line else { break };
        let ans = solve(&line).unwrap_or_else(|| "ERR".to_string());
        if writeln!(out, "{ans}").is_err() || out.flush().is_err() {
            break;
        }
    }
}
