// [초보 안내] Rust 로 짠 SHA-256 과 HMAC-SHA256. 장치.c 의 sha256.h 와 같은 식이다. 외부 라이브러리 없이 표준 라이브러리만 쓴다.
// Rust 기초: fn = 함수, let = 변수(기본은 바꿀 수 없음), let mut = 바꿀 수 있는 변수, &[u8] = 바이트 조각 빌림, pub = 밖에서 쓸 수 있음.
//! SHA-256 / HMAC-SHA256 (FIPS 180-4, RFC 2104) — std 만 사용. 장치.c 의 sha256.h 와 같은 식.

// K: 표준에 정해진 64 개 상수
const K: [u32; 64] = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01,
    0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc,
    0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147,
    0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116, 0x1e376c08,
    0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
    0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
];

// sha256(parts): 여러 바이트 조각을 이어 붙인 것의 SHA-256 (32 바이트)
pub fn sha256(parts: &[&[u8]]) -> [u8; 32] {
    // 초기 해시 값 8 개
    let mut h: [u32; 8] = [
        0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
    ];
    // 전체 길이 (바이트)
    let total: u64 = parts.iter().map(|p| p.len() as u64).sum();
    // 처리할 버퍼
    let mut buf: Vec<u8> = Vec::with_capacity(128);
    // 조각마다
    for p in parts {
        // 버퍼에 붙이고
        buf.extend_from_slice(p);
        // 64 바이트 블록으로 처리할 수 있는 만큼
        let full = buf.len() / 64 * 64;
        // 블록마다
        for blk in buf[..full].chunks_exact(64) {
            // 압축
            block(&mut h, blk);
        }
        // 처리한 앞부분을 버린다
        buf.drain(..full);
    }
    // 0x80 붙이기
    buf.push(0x80);
    // 56 바이트 자리까지 0 채우기
    while buf.len() % 64 != 56 /* 길이 꼬리 8바이트 자리 */ {
        buf.push(0);
    }
    // 길이(비트)를 큰 끝으로
    buf.extend_from_slice(&(total * 8).to_be_bytes());
    // 남은 블록 처리
    for blk in buf.chunks_exact(64) {
        block(&mut h, blk);
    }
    // 결과 배열
    let mut out = [0u8; 32];
    // 상태 8 개를
    for i in 0..8 {
        // 큰 끝 바이트로
        out[4 * i..4 * i + 4].copy_from_slice(&h[i].to_be_bytes());
    }
    // 결과
    out
}

// block: 64 바이트 블록 하나로 상태를 갱신 (표준 압축 함수)
fn block(h: &mut [u32; 8], p: &[u8]) {
    // 메시지 일정
    let mut w = [0u32; 64];
    // 처음 16 개
    for i in 0..16 {
        w[i] = u32::from_be_bytes([p[4 * i], p[4 * i + 1], p[4 * i + 2], p[4 * i + 3]]);
    }
    // 나머지 48 개
    for i in 16..64 {
        let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
        let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
        // wrapping_add = 넘치면 버리고 32 비트로 감는 덧셈
        w[i] = w[i - 16].wrapping_add(s0).wrapping_add(w[i - 7]).wrapping_add(s1);
    }
    // 작업 변수 = 지금 상태
    let mut v = *h;
    // 64 라운드
    for i in 0..64 {
        let s1 = v[4].rotate_right(6) ^ v[4].rotate_right(11) ^ v[4].rotate_right(25);
        // Ch
        let ch = (v[4] & v[5]) ^ (!v[4] & v[6]);
        let t1 = v[7].wrapping_add(s1).wrapping_add(ch).wrapping_add(K[i]).wrapping_add(w[i]);
        let s0 = v[0].rotate_right(2) ^ v[0].rotate_right(13) ^ v[0].rotate_right(22);
        // Maj
        let mj = (v[0] & v[1]) ^ (v[0] & v[2]) ^ (v[1] & v[2]);
        let t2 = s0.wrapping_add(mj);
        // 한 칸씩 밀기
        v = [t1.wrapping_add(t2), v[0], v[1], v[2], v[3].wrapping_add(t1), v[4], v[5], v[6]];
    }
    // 상태에 더하기
    for i in 0..8 {
        h[i] = h[i].wrapping_add(v[i]);
    }
}

// hmac(key, msg): HMAC-SHA256
pub fn hmac(key: &[u8], msg: &[u8]) -> [u8; 32] {
    // 64 바이트 열쇠 자리
    let mut k0 = [0u8; 64];
    // 열쇠가 64 바이트보다 길면 해시로 줄이고
    if key.len() > 64 {
        k0[..32].copy_from_slice(&sha256(&[key]));
    // 아니면 그대로
    } else {
        k0[..key.len()].copy_from_slice(key);
    }
    // 안쪽 패드 (0x36 XOR)
    let ipad: Vec<u8> = k0.iter().map(|b| b ^ 0x36).collect();
    // 바깥 패드 (0x5c XOR)
    let opad: Vec<u8> = k0.iter().map(|b| b ^ 0x5c).collect();
    // 안쪽 해시
    let inner = sha256(&[&ipad, msg]);
    // 바깥 해시 = 결과
    sha256(&[&opad, &inner])
}

// eq(a, b): 상수 시간 비교 (길이가 같고, 모든 바이트 XOR 을 OR 한 값이 0)
pub fn eq(a: &[u8], b: &[u8]) -> bool {
    a.len() == b.len() && a.iter().zip(b).fold(0u8, |d, (x, y)| d | (x ^ y)) == 0
}

// 아래는 이 파일의 단위 시험 (cargo test 때만 컴파일)
#[cfg(test)]
mod tests {
    use super::*;
    // hex: 바이트 → 16진수 글자
    fn hex(b: &[u8]) -> String {
        b.iter().map(|x| format!("{:02x}", x)).collect()
    }
    // #[test]: 시험 함수 표시
    #[test]
    // 표준 시험 값들과 비교
    fn 시험값() {
        assert_eq!(hex(&sha256(&[b"abc"])), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
        assert_eq!(
            hex(&hmac(&[0x0b; 20], b"Hi There")),
            "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7"
        );
        assert_eq!(
            hex(&hmac(b"Jefe", b"what do ya want for nothing?")),
            "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"
        );
        // RFC 4231 시험 6: 131 바이트 열쇠 (블록보다 긴 열쇠는 먼저 해시)
        assert_eq!(
            hex(&hmac(&[0xaa; 131], b"Test Using Larger Than Block-Size Key - Hash Key First")),
            "60e431591ee0b67f0d8a26aacbf5b77f8e0bc6213728c5140546040f0ee37f54"
        );
        // 정확히 64 바이트 열쇠는 해시하지 않고 그대로 (경계)
        let k64: Vec<u8> = (0u8..64).collect();
        assert_eq!(hex(&hmac(&k64, b"sixty-four byte key")), "94fbbed2e6254a9d61efd004feddcae9c4fae48c965af84977023ac95ba06435");
        assert!(eq(b"abc", b"abc") && !eq(b"abc", b"abd") && !eq(b"abc", b"ab"));
        assert!(!eq(b"ab", b"ba"), "두 바이트 차가 xor 로 지워지면 안 됨");
    }
}
