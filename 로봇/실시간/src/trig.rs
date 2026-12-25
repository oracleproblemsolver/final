// [초보 안내] Rust 로 직접 짠 sin·cos. 시스템 수학 라이브러리(libm)와 '다른 구현' 을 쓰려고 둔다 — 두 채널이 같은 버그를 함께 갖지 않게.
// 방법: x 를 π/2 의 배수 n 과 나머지 y(|y| ≤ π/4)로 나누고(축약), 작은 y 에서 다항식으로 sin·cos 를 계산한 뒤 n 에 따라 부호·종류를 바꾼다.
//! 자체 삼각함수 — 채널 B 의 수학을 시스템 libm(glibc, IBM 정확 수학 라이브러리 계열) 과 다르게 하려고 둔다.
//! 알고리즘: fdlibm (Sun Microsystems, 1993 — "Permission to use, copy, modify, and distribute this software is freely
//! granted, provided that this notice is preserved.") 의 Cody-Waite π/2 축약 + [-π/4, π/4] 최소최대 다항식.
//! 범위: |x| ≤ 2¹⁹·π/2 (이 감시기의 각은 수십 rad 이하). 범위 밖·NaN 은 NaN → 결정이 인증되지 않아 제동.
//! 정확도는 test_로봇_실시간.py 가 mpmath(정확히 반올림한 값)와 ulp 단위로 비교한다.

// 층 (칼럼 2장): 아래 계수와 π/2 분할 상수는 모두 전역 상수 (문헌 값 그대로, 로봇_구간검증 이 π 연분수로 확인).
// 매개변수는 입력 x 하나, 종속변수는 sin x·cos x.
// sin 다항식 계수 (fdlibm 문헌 값)
const S1: f64 = -1.666_666_666_666_663_243_48e-01;
const S2: f64 = 8.333_333_333_322_489_461_24e-03;
const S3: f64 = -1.984_126_982_985_794_931_34e-04;
const S4: f64 = 2.755_731_370_707_006_767_89e-06;
const S5: f64 = -2.505_076_025_340_686_341_95e-08;
const S6: f64 = 1.589_690_995_211_550_102_21e-10;

// cos 다항식 계수
const C1: f64 = 4.166_666_666_666_660_190_37e-02;
const C2: f64 = -1.388_888_888_887_410_957_49e-03;
const C3: f64 = 2.480_158_728_947_672_941_78e-05;
const C4: f64 = -2.755_731_435_139_066_330_35e-07;
const C5: f64 = 2.087_572_321_298_174_827_90e-09;
const C6: f64 = -1.135_964_755_778_819_482_65e-11;

// 2/π
const INVPIO2: f64 = std::f64::consts::FRAC_2_PI;
// π/2 를 세 조각으로 나눈 값들 (정밀한 축약을 위해 — Cody-Waite 방법)
const PIO2_1: f64 = 1.570_796_326_734_125_614_17e+00;
const PIO2_1T: f64 = 6.077_100_506_506_192_249_32e-11;
const PIO2_2: f64 = 6.077_100_506_303_965_976_60e-11;
const PIO2_2T: f64 = 2.022_266_248_795_950_631_54e-21;
const PIO2_3: f64 = 2.022_266_248_711_166_455_80e-21;
const PIO2_3T: f64 = 8.478_427_660_368_899_569_97e-32;

// k_sin(x, y, iy): 작은 x(+ 보정 y) 의 sin 다항식
fn k_sin(x: f64, y: f64, iy: bool) -> f64 {
    // x²
    let z = x * x;
    // x³
    let v = z * x;
    // 다항식 뒷부분
    let r = S2 + z * (S3 + z * (S4 + z * (S5 + z * S6)));
    // 보정 y 가 없으면
    if !iy {
        // x + x³ (S1 + x² r)
        x + v * (S1 + z * r)
    // 보정이 있으면 그것까지 반영
    } else {
        x - ((z * (0.5 * y - v * r) - y) - v * S1)
    }
}

// k_cos(x, y): 작은 x 의 cos 다항식
fn k_cos(x: f64, y: f64) -> f64 {
    // x²
    let z = x * x;
    // x⁴
    let w = z * z;
    // 다항식 뒷부분
    let r = z * (C1 + z * (C2 + z * C3)) + w * w * (C4 + z * (C5 + z * C6));
    // x²/2
    let hz = 0.5 * z;
    // 1 − x²/2
    let w = 1.0 - hz;
    // 반올림 오차를 줄이는 보정 합산
    w + (((1.0 - w) - hz) + (z * r - x * y))
}

// exp_bits: 실수의 지수 비트 (크기 자릿수)
fn exp_bits(x: f64) -> i64 {
    ((x.to_bits() >> 52) & 0x7ff) as i64
}

/// x = n·π/2 + (y0 + y1)
// rem_pio2(x): x = n·π/2 + (y0 + y1) 로 나눈다 (너무 크거나 nan 이면 None)
fn rem_pio2(x: f64) -> Option<(i64, f64, f64)> {
    // 범위 밖이면 None
    if !x.is_finite() || x.abs() > 823_549.6 {
        return None;
    }
    // x × 2/π
    let f = x * INVPIO2;
    // 가장 가까운 정수로 반올림 (큰 수를 더했다 빼는 요령)
    let fnr = (f + 6_755_399_441_055_744.0) - 6_755_399_441_055_744.0; // 0x1.8p52: 가장 가까운 정수
    // n
    let n = fnr as i64;
    // 첫째 단계 나머지
    let mut r = x - fnr * PIO2_1;
    // 보정
    let mut w = fnr * PIO2_1T;
    // y0
    let mut y0 = r - w;
    // x 의 지수
    let j = exp_bits(x);
    // 나머지가 크게 작아졌으면(상쇄가 커서 정밀도를 잃었으면) 둘째 단계
    if j - exp_bits(y0) > 16 {
        let t = r;
        w = fnr * PIO2_2;
        r = t - w;
        w = fnr * PIO2_2T - ((t - r) - w);
        y0 = r - w;
        // 더 작아졌으면 셋째 단계
        if j - exp_bits(y0) > 49 {
            let t = r;
            w = fnr * PIO2_3;
            r = t - w;
            w = fnr * PIO2_3T - ((t - r) - w);
            y0 = r - w;
        }
    }
    // 보정 y1
    let y1 = (r - y0) - w;
    // (n, y0, y1)
    Some((n, y0, y1))
}

// sin(x)
pub fn sin(x: f64) -> f64 {
    // |x|
    let a = x.abs();
    // π/4 이하면
    if a <= 0.785_398_163_397_448_2 {
        // 아주 작으면 sin x = x
        if a < 1.490_116_119_384_765_6e-8 {
            return x;
        }
        // 다항식
        return k_sin(x, 0.0, false);
    }
    // 아니면 축약해서
    match rem_pio2(x) {
        // 범위 밖은 NaN
        None => f64::NAN,
        // n mod 4 에 따라 sin/cos 와 부호를 고른다
        Some((n, y0, y1)) => match n & 3 {
            0 => k_sin(y0, y1, true),
            1 => k_cos(y0, y1),
            2 => -k_sin(y0, y1, true),
            _ => -k_cos(y0, y1),
        },
    }
}

// cos(x)
pub fn cos(x: f64) -> f64 {
    // |x|
    let a = x.abs();
    // π/4 이하면
    if a <= 0.785_398_163_397_448_2 {
        // 아주 작으면 1
        if a < 7.450_580_596_923_828e-9 {
            return 1.0;
        }
        // 다항식
        return k_cos(x, 0.0);
    }
    // 축약해서
    match rem_pio2(x) {
        // 범위 밖은 NaN
        None => f64::NAN,
        // n mod 4 에 따라
        Some((n, y0, y1)) => match n & 3 {
            0 => k_cos(y0, y1),
            1 => -k_sin(y0, y1, true),
            2 => -k_cos(y0, y1),
            _ => k_sin(y0, y1, true),
        },
    }
}

// 아래는 단위 시험
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    // 0 과 여러 점에서 시스템 sin·cos 와 거의 같은지
    fn 값() {
        assert_eq!(sin(0.0), 0.0);
        assert_eq!(cos(0.0), 1.0);
        for i in -2000..2000 {
            let x = i as f64 * 0.0137;
            assert!((sin(x) - x.sin()).abs() <= 2.3e-16);
            assert!((cos(x) - x.cos()).abs() <= 2.3e-16);
        }
        assert!(sin(1e7).is_nan());
        assert!(cos(f64::NAN).is_nan());
    }
    // ulp: 두 실수 사이에 실수가 몇 칸 있는지 (오차를 '칸' 으로 재기)
    fn ulp(a: f64, b: f64) -> u64 {
        let (x, y) = (a.to_bits() as i64, b.to_bits() as i64);
        if (x < 0) != (y < 0) {
            return if a == b { 0 } else { u64::MAX };
        }
        (x - y).unsigned_abs()
    }

    #[test]
    // 무작위 20 만 점에서 시스템 libm 과 1 ulp 안인지
    fn 시스템_libm_과_1ulp_안() {
        // fdlibm 과 glibc 는 둘 다 1 ulp 안이라 서로 많아야 1 ulp 다르다. 축약 단계를 빼먹는 등의 결함은
        // 0 근처(π/2 배수 근처)에서 수십~수백만 ulp 로 드러난다
        let mut s = 12345u64;
        let mut worst = 0u64;
        for i in 0..200_000 {
            s ^= s << 13;
            s ^= s >> 7;
            s ^= s << 17;
            let x = if i % 2 == 0 {
                (s as f64 / u64::MAX as f64 - 0.5) * 2000.0
            } else {
                let n = (s % 400_000) as f64 - 200_000.0;
                let y = n * std::f64::consts::FRAC_PI_2;
                f64::from_bits((y.to_bits() as i64 + (s % 7) as i64 - 3) as u64)
            };
            worst = worst.max(ulp(sin(x), x.sin())).max(ulp(cos(x), x.cos()));
        }
        assert!(worst <= 1, "최악 {} ulp", worst);
        for x in [1e-9, -3e-9, 1.4e-8, 7.4e-9, 0.785398163397448, 0.7853981633974484] {
            assert!(ulp(sin(x), x.sin()) <= 1 && ulp(cos(x), x.cos()) <= 1, "{}", x);
        }
    }

    #[test]
    // π/2 배수 근처(축약이 어려운 곳)에서도 맞는지
    fn 반파이_배수_근처_축약() {
        // n·π/2 에 아주 가까운 x 는 Cody-Waite 의 둘째·셋째 단계 축약을 탄다 — libm 과 1e-15 안
        for n in 1..2000i64 {
            let x = n as f64 * std::f64::consts::FRAC_PI_2;
            for d in [-2i64, -1, 0, 1, 2] {
                let y = f64::from_bits((x.to_bits() as i64 + d) as u64);
                assert!((sin(y) - y.sin()).abs() <= 1e-15, "sin {}", y);
                assert!((cos(y) - y.cos()).abs() <= 1e-15, "cos {}", y);
            }
        }
    }
}
