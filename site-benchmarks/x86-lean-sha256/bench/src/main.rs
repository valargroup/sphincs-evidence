//! Time leanSPHINCS with SHA-256 (the phone benchmark's experimental build)
//! the way the custody machine timed the SLH-DSA sets: one key from a fixed
//! seed, the same 30 fixture messages signed in order on one core, every
//! signature verified outside the timer. Each message is signed as its
//! SHA-256 digest, as the phone benchmark does.
use sha2::{Digest, Sha256};
use std::time::Instant;

fn main() {
    let seed = [1u8; 32];
    let start = Instant::now();
    let pk = lean_sha256_128::key_gen(&seed);
    let setup = start.elapsed().as_secs_f64();
    println!("set,message,setup_s,sign_s,signature_bytes");
    for number in 130u32..160 {
        let mut message = b"ZPQ-SHA2-160 fixture message no.".to_vec();
        message.extend(number.to_be_bytes());
        let digest: [u8; 32] = Sha256::digest(&message).into();
        let start = Instant::now();
        let sig = lean_sha256_128::sign(&seed, &digest);
        let signing = start.elapsed().as_secs_f64();
        assert!(lean_sha256_128::verify(&pk, &digest, &sig));
        let bytes = sig.to_bytes().len();
        assert_eq!(bytes, 7740);
        println!("leanSPHINCS-SHA256-128,{number},{setup:.6},{signing:.6},{bytes}");
    }
}
