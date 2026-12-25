// [초보 안내] Rust 빌드 스크립트 — cargo 가 감시기를 컴파일하기 전에 먼저 실행한다. C 커널2 를 gcc 로 컴파일해 정적 라이브러리로 묶어 링크하게 한다.
//! C 커널2(로봇/커널/안전커널2.c) 를 Python 쪽과 같은 '같은 비트' 플래그로 컴파일해 정적으로 링크한다.
// 환경변수 읽기
use std::env;
// 경로
use std::path::PathBuf;
// 외부 명령 실행
use std::process::Command;

// main: 빌드 스크립트 시작점
fn main() {
    // SK2_SOURCE: 크레이트를 다른 곳에 복사해 빌드할 때 (cargo mutants 등) 커널 소스 위치
    println!("cargo:rerun-if-env-changed=SK2_SOURCE");
    // 커널 소스 위치 (환경변수가 있으면 그것, 없으면 ../커널/안전커널2.c)
    let src = match env::var("SK2_SOURCE") {
        Ok(p) => PathBuf::from(p),
        Err(_) => PathBuf::from(env::var("CARGO_MANIFEST_DIR").unwrap()).join("../커널/안전커널2.c"),
    };
    // cargo 가 정해 준 출력 폴더
    let out = PathBuf::from(env::var("OUT_DIR").unwrap());
    // 목적 파일
    let obj = out.join("sk2.o");
    // 정적 라이브러리
    let lib = out.join("libsk2.a");
    // gcc 로 컴파일 (파이썬 쪽과 같은 '같은 비트' 플래그)
    let st = Command::new("gcc")
        .args(["-std=c11", "-O2", "-ffp-contract=off", "-fno-fast-math", "-fPIC", "-Wall", "-Wextra", "-Wpedantic",
               "-Wconversion", "-Wshadow", "-Wdouble-promotion", "-Wcast-qual", "-Wstrict-prototypes", "-Werror", "-c"])
        .arg(&src).arg("-o").arg(&obj).status().expect("gcc 실행");
    // 실패하면 빌드 중단
    assert!(st.success(), "안전커널2.c 컴파일 실패");
    // ar 로 정적 라이브러리 묶기
    // [초보 안내] 공간 C 커널3 도 같은 방식으로 컴파일해 같은 정적 라이브러리에 넣는다
    println!("cargo:rerun-if-env-changed=SK3_SOURCE");
    let src3 = match env::var("SK3_SOURCE") {
        Ok(p) => PathBuf::from(p),
        Err(_) => PathBuf::from(env::var("CARGO_MANIFEST_DIR").unwrap()).join("../커널/안전커널3.c"),
    };
    let obj3 = out.join("sk3.o");
    let st = Command::new("gcc")
        .args(["-std=c11", "-O2", "-ffp-contract=off", "-fno-fast-math", "-fPIC", "-Wall", "-Wextra", "-Wpedantic",
               "-Wconversion", "-Wshadow", "-Wdouble-promotion", "-Wcast-qual", "-Wstrict-prototypes", "-Werror", "-c"])
        .arg(&src3).arg("-o").arg(&obj3).status().expect("gcc 실행");
    assert!(st.success(), "안전커널3.c 컴파일 실패");
    println!("cargo:rerun-if-changed={}", src3.display());
    // [초보 안내] 5계 C 커널5 도 같은 방식으로 (SK5_SOURCE 가 있으면 그 경로)
    println!("cargo:rerun-if-env-changed=SK5_SOURCE");
    let src5 = match env::var("SK5_SOURCE") {
        Ok(p) => PathBuf::from(p),
        Err(_) => PathBuf::from(env::var("CARGO_MANIFEST_DIR").unwrap()).join("../커널/안전커널5.c"),
    };
    let obj5 = out.join("sk5.o");
    let st = Command::new("gcc")
        .args(["-std=c11", "-O2", "-ffp-contract=off", "-fno-fast-math", "-fPIC", "-Wall", "-Wextra", "-Wpedantic",
               "-Wconversion", "-Wshadow", "-Wdouble-promotion", "-Wcast-qual", "-Wstrict-prototypes", "-Werror", "-c"])
        .arg(&src5).arg("-o").arg(&obj5).status().expect("gcc 실행");
    assert!(st.success(), "안전커널5.c 컴파일 실패");
    println!("cargo:rerun-if-changed={}", src5.display());
    let _ = std::fs::remove_file(&lib);
    let st = Command::new("ar").arg("rcs").arg(&lib).arg(&obj).arg(&obj3).arg(&obj5).status().expect("ar 실행");
    assert!(st.success());
    // 라이브러리 찾을 폴더
    println!("cargo:rustc-link-search=native={}", out.display());
    // sk2 를 정적으로 링크
    println!("cargo:rustc-link-lib=static=sk2");
    // 수학 라이브러리
    println!("cargo:rustc-link-lib=m");
    // 소스가 바뀌면 다시 빌드
    println!("cargo:rerun-if-changed={}", src.display());
}
