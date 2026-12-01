//! Native per-compression and per-short-hash timings: in-repo sha256/blake2s vs RustCrypto
//! sha2 0.11 / blake2 0.10. Median of 15 runs, chained so each call depends on the last.
use std::hint::black_box;
use std::time::Instant;

fn pattern(n: usize) -> Vec<u8> { (0..n).map(|j| j as u8).collect() }
fn hex(d: &[u8]) -> String { d.iter().map(|b| format!("{b:02x}")).collect() }

fn verify(vectors_dir: &str) -> bool {
    let sha = std::fs::read_to_string(format!("{vectors_dir}/sha256/src/test_vectors.txt")).unwrap();
    let b2s = std::fs::read_to_string(format!("{vectors_dir}/blake2s/src/test_vectors.txt")).unwrap();
    let fs: [(&str, &str, &str, fn(&[u8]) -> Vec<u8>); 4] = [
        ("in-repo sha256", &sha, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", |m| sha256::hash(m).to_vec()),
        ("sha2 0.11", &sha, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", |m| <sha2::Sha256 as sha2::Digest>::digest(m).to_vec()),
        ("in-repo blake2s", &b2s, "508c5e8c327c14e2e1a72ba34eeb452f37458b209ed63a294d999b4c86675982", |m| blake2s::hash(m).to_vec()),
        ("blake2 0.10 Blake2s256", &b2s, "508c5e8c327c14e2e1a72ba34eeb452f37458b209ed63a294d999b4c86675982", |m| <blake2::Blake2s256 as blake2::Digest>::digest(m).to_vec()),
    ];
    let mut all = true;
    for (name, lines, abc, f) in fs {
        let mut ok = 0;
        let mut total = 0;
        for (n, l) in lines.lines().enumerate() { total += 1; ok += (hex(&f(&pattern(n))) == l) as usize; }
        total += 1; ok += (hex(&f(b"abc")) == abc) as usize;
        println!("verify {name}: {ok}/{total}");
        all &= ok == total;
    }
    // compression chains agree
    let blk: [u8; 64] = pattern(71)[7..].try_into().unwrap();
    let (mut a, mut b) = ([1u32, 2, 3, 4, 5, 6, 7, 8], [1u32, 2, 3, 4, 5, 6, 7, 8]);
    for _ in 0..3 { sha256::compress(&mut a, &blk); sha2::block_api::compress256(&mut b, &[blk]); }
    println!("verify compress chain in-repo == sha2: {}", a == b);
    all & (a == b)
}

fn time<F: FnMut()>(iters: u64, mut f: F) -> f64 {
    for _ in 0..iters / 10 { f(); }
    let mut runs: Vec<f64> = (0..15).map(|_| {
        let t = Instant::now();
        for _ in 0..iters { f(); }
        t.elapsed().as_nanos() as f64 / iters as f64
    }).collect();
    runs.sort_by(|a, b| a.partial_cmp(b).unwrap());
    runs[7]
}

fn short<const L: usize>(label: &str) {
    let m: [u8; L] = pattern(L).try_into().unwrap();
    let it = 400_000;
    // Chain: feed the first digest byte back into the message so calls cannot overlap or be hoisted.
    let mut x = m;
    let a = time(it, || { let d = sha256::hash(black_box(&x)); x[0] = d[0]; });
    let b = time(it, || { let d = <sha2::Sha256 as sha2::Digest>::digest(black_box(&x)); x[0] = d[0]; });
    let c = time(it, || { let d = blake2s::hash(black_box(&x)); x[0] = d[0]; });
    let e = time(it, || { let d = <blake2::Blake2s256 as blake2::Digest>::digest(black_box(&x)); x[0] = d[0]; });
    println!("{label} len {L:3}: in-repo sha256 {a:7.1} ns | sha2 0.11 {b:7.1} ns | in-repo blake2s {c:7.1} ns | blake2 0.10 {e:7.1} ns");
    black_box(x);
}

fn main() {
    let dir = std::env::args().nth(1).expect("path to sphincs.art/crates");
    assert!(verify(&dir), "test vectors failed");
    let backend = if cfg!(sha2_backend = "soft") { "soft (forced)" } else { "default (runtime detect)" };
    println!("sha2 backend: {backend}");
    let blk: [u8; 64] = pattern(64).try_into().unwrap();
    let it = 2_000_000;
    let mut st = sha256::IV;
    let a = time(it, || sha256::compress(black_box(&mut st), black_box(&blk)));
    let b = time(it, || sha2::block_api::compress256(black_box(&mut st), std::slice::from_ref(black_box(&blk))));
    let c = time(it, || blake2s::compress(black_box(&mut st), black_box(&blk), black_box(64), false));
    println!("compress: in-repo sha256 {a:6.1} ns | sha2 0.11 compress256 {b:6.1} ns | in-repo blake2s {c:6.1} ns | blake2 0.10 n/a (no public compress)");
    short::<64>("hash");
    short::<83>("hash");
    short::<91>("hash");
    black_box(st);
}
