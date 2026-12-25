//! 실행 파일: 웹 UI 서버 + CI용 명령줄.
//!
//! ```text
//! oracle-verifier                 웹 UI (http://localhost:8080, PORT로 변경)
//! oracle-verifier check           모든 층을 돌려 요약을 찍고, 원본이 하나라도 증명이 아니면 종료 코드 1
//! oracle-verifier json            표준 입력의 JSON 요청 하나를 판정해 표준 출력에 JSON (웹 서비스가 쓴다)
//! oracle-verifier report [파일]    Markdown 감사 보고서를 쓴다 (기본 report.md), 종료 코드는 check와 같음
//! ```
//!
//! 판정은 모두 Rust에서 하고, 브라우저는 결과 JSON을 그리기만 한다.

use std::process::ExitCode;

use oracle_verifier::layers::{curve, exp_fixed, feeds, median, merkle, merkle_spec, sorting};
use oracle_verifier::{overview, report};
use serde_json::{Value, json};
use tiny_http::{Header, Method, Request, Response, Server};

/// UI는 실행 파일 안에 넣어 둔다. 파일 하나만 있으면 어디서든 돈다.
/// 요청 본문의 상한 (메모리를 채우는 공격을 막는다)
const MAX_BODY: u64 = 64 * 1024;
const INDEX_HTML: &str = include_str!("../static/index.html");

fn main() -> ExitCode {
    sorting::quiet_panics();
    let args: Vec<String> = std::env::args().skip(1).collect();
    match args.first().map(String::as_str) {
        Some("check") => check(),
        Some("report") => {
            let path = args.get(1).cloned().unwrap_or_else(|| "report.md".into());
            let (md, gate) = report::markdown(&report::today());
            if let Err(e) = std::fs::write(&path, md) {
                eprintln!("보고서를 쓸 수 없음: {e}");
                return ExitCode::from(2);
            }
            println!("보고서: {path}");
            exit(&gate)
        }
        Some("json") => json_once(),
        Some("serve") | None => {
            serve();
            ExitCode::SUCCESS
        }
        Some(other) => {
            eprintln!("모르는 명령: {other}\n사용법: oracle-verifier [serve | check | json | report [파일]]");
            ExitCode::from(2)
        }
    }
}

/// CI용: 표를 찍고 관문 결과로 종료 코드를 정한다.
fn check() -> ExitCode {
    let map = overview::build();
    println!("{:<26} {:<6} {:>8} {:>8} {:>10} {:>8}", "층", "원본", "검증기", "기준선", "경우", "ms");
    for r in &map {
        let mk = |k: usize| if r.mutants > 0 { format!("{k}/{}", r.mutants) } else { "-".into() };
        println!(
            "{:<26} {:<6} {:>8} {:>8} {:>10} {:>8}",
            r.layer, r.original, mk(r.verifier_kills), mk(r.baseline_kills), r.cases, r.elapsed_ms
        );
    }
    exit(&report::gate(&map))
}

fn exit(g: &report::Gate) -> ExitCode {
    if g.passed {
        println!("관문 통과");
        ExitCode::SUCCESS
    } else {
        for f in &g.failures {
            eprintln!("관문 실패: {f}");
        }
        ExitCode::from(1)
    }
}

/// 표준 입력의 요청 하나를 판정한다. 네트워크를 쓰지 않으므로 가둔 채로 돌릴 수 있다.
fn json_once() -> ExitCode {
    use std::io::Read;
    let mut text = String::new();
    let read = std::io::stdin().take(MAX_BODY).read_to_string(&mut text);
    let result = match (read, serde_json::from_str::<Value>(&text)) {
        (Ok(_), Ok(req)) => judge(&req),
        _ => Err("요청이 JSON 이 아님".into()),
    };
    println!("{}", result.unwrap_or_else(|e| json!({ "error": e })));
    ExitCode::SUCCESS
}

/// 층 하나를 판정한다. 범위 제한(clamp)은 층마다 다시 건다.
fn judge(req: &Value) -> Result<Value, String> {
    let n = |k: &str, d: u64| req[k].as_u64().unwrap_or(d);
    Ok(match req["layer"].as_str().unwrap_or("") {
        "overview" => timed(|| {
            let map = overview::build();
            let g = report::gate(&map);
            json!({ "map": map, "gate": { "passed": g.passed, "failures": g.failures } })
        }),
        "exp" => timed(|| {
            let (v, b) = exp_fixed::run((n("scale", 18) as u32).clamp(2, 18), n("tol", 32) as u128);
            json!({ "verifier": v, "baseline": b })
        }),
        "median" => timed(|| {
            let (v, b) = median::run(n("max_n", 5) as usize);
            json!({ "verifier": v, "baseline": b })
        }),
        // 정렬: 강한 명세를 검증기 열로, 약한 명세를 추가 열로
        "sort" => timed(|| {
            let (w, s, b) = sorting::run(n("max_n", 5) as usize);
            json!({ "verifier": s, "baseline": b, "weak": w })
        }),
        // 머클: 구현 판정 + 명세 자체 판정
        "merkle" => timed(|| {
            let (v, b) = merkle::run(n("max", 40) as usize);
            json!({ "verifier": v, "baseline": b, "specs": merkle_spec::run(n("spec_len", 6) as usize) })
        }),
        "curve" => timed(|| {
            let (v, b, l) = curve::run();
            json!({ "verifier": v, "baseline": b, "layers": l, "layer_names": curve::LAYERS, "p": curve::P })
        }),
        "feeds" => {
            let fs = feeds::parse_feeds(req["text"].as_str().unwrap_or(""))?;
            let report = feeds::analyze(&fs, n("tol", 10));
            json!({ "feeds": fs, "report": report })
        }
        other => return Err(format!("없는 층: {other}")),
    })
}

fn serve() {
    let port = std::env::var("PORT").unwrap_or_else(|_| "8080".into());
    // 기본은 이 컴퓨터에서만. 밖으로 열어야 하면 HOST=0.0.0.0 을 직접 준다.
    let host = std::env::var("HOST").unwrap_or_else(|_| "127.0.0.1".into());
    let server = Server::http(format!("{host}:{port}")).expect("서버를 열 수 없음 (포트가 이미 쓰이는지 확인)");
    println!("블록체인 오라클 검증기: http://localhost:{port}");
    for req in server.incoming_requests() {
        // 판정은 CPU를 쓰므로 요청마다 스레드 하나
        std::thread::spawn(move || handle(req));
    }
}

/// "a=1&b=2" 에서 key의 값을 꺼낸다.
fn query<'a>(url: &'a str, key: &str) -> Option<&'a str> {
    url.split_once('?')?.1.split('&').find_map(|kv| {
        let (k, v) = kv.split_once('=')?;
        (k == key).then_some(v)
    })
}

fn num<T: std::str::FromStr>(url: &str, key: &str, default: T) -> T {
    query(url, key).and_then(|v| v.parse().ok()).unwrap_or(default)
}

/// 판정 결과에 걸린 시간을 붙인다 (효율성 보고용)
fn timed<F: FnOnce() -> Value>(f: F) -> Value {
    let t = std::time::Instant::now();
    let mut v = f();
    v["elapsed_ms"] = json!(t.elapsed().as_millis());
    v
}

fn handle(mut req: Request) {
    let url = req.url().to_string();
    let path = url.split('?').next().unwrap_or("/").to_string();
    let html = |s: String, ctype: &str| {
        Response::from_string(s).with_header(Header::from_bytes("Content-Type", ctype).unwrap())
    };

    let result: Result<Value, String> = match (req.method(), path.as_str()) {
        (Method::Get, "/") => {
            let _ = req.respond(html(INDEX_HTML.into(), "text/html; charset=utf-8"));
            return;
        }
        // 감사 보고서 내려받기
        (Method::Get, "/api/report.md") => {
            let (md, _) = report::markdown(&report::today());
            let resp = html(md, "text/markdown; charset=utf-8").with_header(
                Header::from_bytes("Content-Disposition", "attachment; filename=\"oracle-report.md\"").unwrap(),
            );
            let _ = req.respond(resp);
            return;
        }
        // 계산은 모두 judge 하나로 (명령줄 json 과 같은 길)
        (Method::Get, "/api/overview") => judge(&json!({ "layer": "overview" })),
        (Method::Get, "/api/exp") => {
            judge(&json!({ "layer": "exp", "scale": num(&url, "scale", 18u64), "tol": num(&url, "tol", 32u64) }))
        }
        (Method::Get, "/api/median") => judge(&json!({ "layer": "median", "max_n": num(&url, "max_n", 5u64) })),
        (Method::Get, "/api/sort") => judge(&json!({ "layer": "sort", "max_n": num(&url, "max_n", 5u64) })),
        (Method::Get, "/api/merkle") => {
            judge(&json!({ "layer": "merkle", "max": num(&url, "max", 40u64), "spec_len": num(&url, "spec_len", 6u64) }))
        }
        (Method::Get, "/api/curve") => judge(&json!({ "layer": "curve" })),
        (Method::Get, "/api/feeds/preset") => {
            Ok(json!({ "text": feeds::preset(query(&url, "name").unwrap_or("honest")) }))
        }
        (Method::Post, "/api/feeds") => {
            use std::io::Read;
            let mut body = String::new();
            let _ = req.as_reader().take(MAX_BODY).read_to_string(&mut body);
            judge(&json!({ "layer": "feeds", "text": body, "tol": num(&url, "tol", 10u64) }))
        }
        _ => Err(format!("없는 경로: {path}")),
    };

    let (status, body) = match result {
        Ok(v) => (200, v.to_string()),
        Err(e) => (400, json!({ "error": e }).to_string()),
    };
    let _ = req.respond(html(body, "application/json; charset=utf-8").with_status_code(status));
}
