//! Thumb-2 (thumbv8m.main) compression and short-hash benchmarks under QEMU mps2-an505.
//! QEMU's loader device writes [mode, iters, len] at CFG before reset; QEMU's libinsn plugin
//! counts executed instructions. Per-call cost = (count(iters=N) - count(iters=0)) / N.
#![no_std]
#![no_main]

use core::hint::black_box;
use cortex_m_rt::entry;
use cortex_m_semihosting::{debug, hprintln};
use panic_semihosting as _;

core::arch::global_asm!(include_str!(env!("SHA256_ASM")), options(raw));
core::arch::global_asm!(include_str!(env!("B2S_ASM")), options(raw));

unsafe extern "C" {
    static sha256_k: [u32; 65];
    static b2s_sigma_ofs: [u32; 44];
    fn sha256_compress_asm(state: *mut u32, block: *const u32, k: *const u32);
    fn b2s_compress_asm(h: *mut u32, m: *const u32, t: u32, f: u32, table: *const u32);
}

const CFG: *const u32 = 0x3810_0000 as *const u32;

#[repr(align(4))]
struct Al<const L: usize>([u8; L]);

/// RAM copies of the asm tables, as on the device.
static mut K_RAM: [u32; 65] = [0; 65];
static mut SIGMA_RAM: [u32; 44] = [0; 44];

fn k() -> &'static [u32; 65] { unsafe { &*core::ptr::addr_of!(K_RAM) } }
fn sigma() -> &'static [u32; 44] { unsafe { &*core::ptr::addr_of!(SIGMA_RAM) } }

const B2S_H0: u32 = 0x6a09e667 ^ 0x0101_0020;

/// SHA-256 of any input with the hand-written compression (general padding).
fn asm_sha256(msg: &[u8]) -> [u8; 32] {
    let mut st = sha256::IV;
    let mut blk = Al([0u8; 64]);
    let mut chunks = msg.chunks_exact(64);
    for c in &mut chunks {
        blk.0.copy_from_slice(c);
        unsafe { sha256_compress_asm(st.as_mut_ptr(), blk.0.as_ptr().cast(), k().as_ptr()) };
    }
    let rem = chunks.remainder();
    let mut tail = Al([0u8; 128]);
    tail.0[..rem.len()].copy_from_slice(rem);
    tail.0[rem.len()] = 0x80;
    let nb = if rem.len() + 9 > 64 { 2 } else { 1 };
    tail.0[64 * nb - 8..64 * nb].copy_from_slice(&((msg.len() as u64) * 8).to_be_bytes());
    for b in 0..nb {
        unsafe { sha256_compress_asm(st.as_mut_ptr(), tail.0[64 * b..].as_ptr().cast(), k().as_ptr()) };
    }
    let mut out = [0u8; 32];
    for (o, w) in out.chunks_exact_mut(4).zip(st) { o.copy_from_slice(&w.to_be_bytes()); }
    out
}

/// The level192 adapter's fixed-length form (thumb2.rs `hash_short`): build the padded blocks,
/// then compress them. `L` is 64, 83 or 91 here (2 blocks each).
#[inline(never)]
fn asm_sha256_short<const L: usize>(msg: &[u8; L]) -> [u8; 32] {
    const { assert!(L + 9 <= 128 && L + 9 > 64) };
    let mut blocks = Al([0u8; 128]);
    blocks.0[..L].copy_from_slice(msg);
    blocks.0[L] = 0x80;
    blocks.0[120..].copy_from_slice(&((L as u64) * 8).to_be_bytes());
    let mut st = sha256::IV;
    for b in 0..2 {
        unsafe { sha256_compress_asm(st.as_mut_ptr(), blocks.0[64 * b..].as_ptr().cast(), k().as_ptr()) };
    }
    let mut out = [0u8; 32];
    for (o, w) in out.chunks_exact_mut(4).zip(st) { o.copy_from_slice(&w.to_be_bytes()); }
    out
}

/// BLAKE2s-256 of any input (< 4 GiB) with the hand-written compression.
#[inline(never)]
fn asm_b2s(msg: &[u8]) -> [u8; 32] {
    let mut h = blake2s::IV;
    h[0] = B2S_H0;
    let nblocks = if msg.is_empty() { 1 } else { msg.len().div_ceil(64) };
    let mut blk = Al([0u8; 64]);
    for b in 0..nblocks {
        let start = 64 * b;
        let end = (start + 64).min(msg.len());
        blk.0 = [0; 64];
        blk.0[..end - start].copy_from_slice(&msg[start..end]);
        let last = b + 1 == nblocks;
        let f = if last { u32::MAX } else { 0 };
        unsafe { b2s_compress_asm(h.as_mut_ptr(), blk.0.as_ptr().cast(), end as u32, f, sigma().as_ptr()) };
    }
    let mut out = [0u8; 32];
    for (o, w) in out.chunks_exact_mut(4).zip(h) { o.copy_from_slice(&w.to_le_bytes()); }
    out
}

#[inline(never)]
fn asm_b2s_short<const L: usize>(msg: &[u8; L]) -> [u8; 32] { asm_b2s(msg) }
#[inline(never)]
fn rs_sha_short<const L: usize>(msg: &[u8; L]) -> [u8; 32] { sha256::hash(msg) }
#[inline(never)]
fn rs_b2s_short<const L: usize>(msg: &[u8; L]) -> [u8; 32] { blake2s::hash(msg) }
#[inline(never)]
fn rc_sha_short<const L: usize>(msg: &[u8; L]) -> [u8; 32] { <sha2::Sha256 as sha2::Digest>::digest(msg).into() }
#[inline(never)]
fn rc_b2s_short<const L: usize>(msg: &[u8; L]) -> [u8; 32] { <blake2::Blake2s256 as blake2::Digest>::digest(msg).into() }

fn unhex(s: &str) -> [u8; 32] {
    let b = s.as_bytes();
    let mut o = [0u8; 32];
    let v = |c: u8| match c { b'0'..=b'9' => c - b'0', b'a'..=b'f' => c - b'a' + 10, _ => panic!("hex") };
    for i in 0..32 { o[i] = v(b[2 * i]) << 4 | v(b[2 * i + 1]); }
    o
}

static PATTERN: [u8; 192] = {
    let mut p = [0u8; 192];
    let mut i = 0;
    while i < 192 { p[i] = i as u8; i += 1; }
    p
};

fn verify() -> bool {
    let mut ok = true;
    let sha_lines = include_str!("../../../src/sphincs.art/crates/sha256/src/test_vectors.txt");
    let b2s_lines = include_str!("../../../src/sphincs.art/crates/blake2s/src/test_vectors.txt");
    let fns_sha: [(&str, fn(&[u8]) -> [u8; 32]); 3] = [
        ("asm sha256_compress_asm", asm_sha256),
        ("in-repo sha256", sha256::hash),
        ("RustCrypto sha2 0.11", |m| <sha2::Sha256 as sha2::Digest>::digest(m).into()),
    ];
    let fns_b2s: [(&str, fn(&[u8]) -> [u8; 32]); 3] = [
        ("asm b2s_compress_asm", asm_b2s),
        ("in-repo blake2s", blake2s::hash),
        ("RustCrypto blake2 0.10 Blake2s256", |m| <blake2::Blake2s256 as blake2::Digest>::digest(m).into()),
    ];
    for (lines, fns, abc) in [
        (sha_lines, &fns_sha, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"),
        (b2s_lines, &fns_b2s, "508c5e8c327c14e2e1a72ba34eeb452f37458b209ed63a294d999b4c86675982"),
    ] {
        for (name, f) in fns.iter() {
            let mut n_ok = 0;
            let mut total = 0;
            for (n, line) in lines.lines().enumerate() {
                total += 1;
                if f(&PATTERN[..n]) == unhex(line) { n_ok += 1; }
            }
            total += 1;
            if f(b"abc") == unhex(abc) { n_ok += 1; }
            hprintln!("verify {}: {}/{}", name, n_ok, total);
            ok &= n_ok == total;
        }
    }
    // The fixed-length forms the benchmarks time.
    macro_rules! short {
        ($l:literal) => {{
            let m: &[u8; $l] = PATTERN[..$l].try_into().unwrap();
            let s = unhex(sha_lines.lines().nth($l).unwrap());
            let b = unhex(b2s_lines.lines().nth($l).unwrap());
            let good = asm_sha256_short(m) == s && rs_sha_short(m) == s && rc_sha_short(m) == s
                && asm_b2s_short(m) == b && rs_b2s_short(m) == b && rc_b2s_short(m) == b;
            hprintln!("verify short forms len {}: {}", $l, good);
            ok &= good;
        }};
    }
    short!(64);
    short!(83);
    short!(91);
    // Compression level, chained 3 times from a non-IV state: asm == in-repo.
    let mut s1 = [1u32, 2, 3, 4, 5, 6, 7, 8];
    let mut s2 = s1;
    let mut s3 = s1;
    let blk = Al(*<&[u8; 64]>::try_from(&PATTERN[7..71]).unwrap());
    for _ in 0..3 {
        unsafe { sha256_compress_asm(s1.as_mut_ptr(), blk.0.as_ptr().cast(), k().as_ptr()) };
        sha256::compress(&mut s2, &blk.0);
        sha2::block_api::compress256(&mut s3, &[blk.0]);
    }
    let good = s1 == s2 && s2 == s3;
    hprintln!("verify sha256 compress chain asm==in-repo==sha2: {}", good);
    ok &= good;
    let mut h1 = [9u32, 8, 7, 6, 5, 4, 3, 2];
    let mut h2 = h1;
    for (t, f) in [(64u32, false), (128, false), (150, true)] {
        unsafe { b2s_compress_asm(h1.as_mut_ptr(), blk.0.as_ptr().cast(), t, if f { u32::MAX } else { 0 }, sigma().as_ptr()) };
        blake2s::compress(&mut h2, &blk.0, t as u64, f);
    }
    let good = h1 == h2;
    hprintln!("verify blake2s compress chain asm==in-repo: {}", good);
    ok &= good;
    let d = <sha2::Sha512 as sha2::Digest>::digest(b"abc");
    let good = d[..4] == [0xdd, 0xaf, 0x35, 0xa1] && d[60..] == [0xa5, 0x4c, 0xa4, 0x9f];
    hprintln!("verify sha2 0.11 Sha512 abc (NIST): {}", good);
    ok &= good;
    ok
}

fn run_short<const L: usize>(mode: u32, iters: u32) {
    let m: &[u8; L] = PATTERN[..L].try_into().unwrap();
    for _ in 0..iters {
        let m = black_box(m);
        let d = match mode {
            7 => asm_sha256_short(m),
            8 => rs_sha_short(m),
            9 => rc_sha_short(m),
            10 => asm_b2s_short(m),
            11 => rs_b2s_short(m),
            12 => rc_b2s_short(m),
            _ => [0; 32],
        };
        black_box(d);
    }
}

#[entry]
fn main() -> ! {
    unsafe {
        K_RAM = core::ptr::read_volatile(core::ptr::addr_of!(sha256_k));
        SIGMA_RAM = core::ptr::read_volatile(core::ptr::addr_of!(b2s_sigma_ofs));
    }
    let (mode, iters, len) = unsafe {
        (core::ptr::read_volatile(CFG), core::ptr::read_volatile(CFG.add(1)), core::ptr::read_volatile(CFG.add(2)))
    };
    let blk = Al(*<&[u8; 64]>::try_from(&PATTERN[..64]).unwrap());
    let mut st = sha256::IV;
    let mut st2 = st;
    match mode {
        0 => {
            let ok = verify();
            hprintln!("VERIFY {}", if ok { "PASS" } else { "FAIL" });
            debug::exit(if ok { debug::EXIT_SUCCESS } else { debug::EXIT_FAILURE });
        }
        1 => for _ in 0..iters { black_box(&mut st); black_box(&blk); },
        2 => for _ in 0..iters {
            unsafe { sha256_compress_asm(black_box(st.as_mut_ptr()), black_box(&blk).0.as_ptr().cast(), k().as_ptr()) }
        },
        3 => for _ in 0..iters { sha256::compress(black_box(&mut st), black_box(&blk.0)) },
        4 => for _ in 0..iters { sha2::block_api::compress256(black_box(&mut st), core::slice::from_ref(black_box(&blk.0))) },
        5 => for _ in 0..iters {
            unsafe { b2s_compress_asm(black_box(st.as_mut_ptr()), black_box(&blk).0.as_ptr().cast(), black_box(64), 0, sigma().as_ptr()) }
        },
        6 => for _ in 0..iters { blake2s::compress(black_box(&mut st), black_box(&blk.0), black_box(64), false) },
        13 => {
            let mut s5 = [0x6a09e667f3bcc908u64, 1, 2, 3, 4, 5, 6, 7];
            let b2 = [7u8; 128];
            for _ in 0..iters { sha2::block_api::compress512(black_box(&mut s5), core::slice::from_ref(black_box(&b2))) }
            black_box(s5);
        }
        7..=12 => match len {
            64 => run_short::<64>(mode, iters),
            83 => run_short::<83>(mode, iters),
            91 => run_short::<91>(mode, iters),
            _ => panic!("len"),
        },
        _ => panic!("mode"),
    }
    st2[0] ^= st[0];
    black_box(st2);
    debug::exit(debug::EXIT_SUCCESS);
    loop {}
}
