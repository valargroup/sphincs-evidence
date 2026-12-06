//! Laptop timings of the Bonsai reference code: setup, signing and verification.
use std::time::Instant;
use zpq_blake2_160::{verify, KeyMode, SigningKey};

fn pct(sorted: &[f64], p: f64) -> f64 {
    // Nearest rank.
    let rank = ((p * sorted.len() as f64).ceil() as usize).clamp(1, sorted.len());
    sorted[rank - 1]
}

fn run(mode: KeyMode, name: &str) {
    let start = Instant::now();
    let key = SigningKey::from_seeds(mode, [1; 20], [2; 20], [3; 20]);
    let setup = start.elapsed().as_secs_f64();
    let pk = key.public_key();
    let mut sign = Vec::new();
    let mut sigs = Vec::new();
    for number in 130u32..160 {
        let mut message = b"ZPQ-B2SB-160 fixture message no.".to_vec();
        message.extend(number.to_be_bytes());
        let start = Instant::now();
        let signature = key.sign(&message);
        sign.push(start.elapsed().as_secs_f64() * 1e3);
        sigs.push((message, signature));
    }
    sign.sort_by(|a, b| a.partial_cmp(b).unwrap());
    // Verification: every signature, 40 passes, one thread.
    let passes = 40;
    let start = Instant::now();
    let mut ok = 0u32;
    for _ in 0..passes {
        for (message, signature) in &sigs {
            ok += u32::from(verify(&pk, message, signature));
        }
    }
    let total = start.elapsed().as_secs_f64();
    let n = (passes * sigs.len()) as f64;
    assert_eq!(ok as f64, n);
    println!(
        "{name}: setup {setup:.3} s; sign median {:.2} ms, p90 {:.2} ms, min {:.2}, max {:.2} (n={}); verify {:.1} us each ({} verifications, one thread)",
        pct(&sign, 0.5), pct(&sign, 0.9), sign[0], sign[sign.len() - 1], sign.len(),
        total / n * 1e6, n as u64
    );
}

fn main() {
    println!("threads available: {}", std::thread::available_parallelism().unwrap());
    run(KeyMode::Regular, "regular");
    run(KeyMode::Custody, "high-volume");
}
