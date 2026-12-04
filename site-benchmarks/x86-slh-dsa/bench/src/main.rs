//! Time SLH-DSA key generation and signing on one core, the way the custody
//! harness times the proposal: a fixed key, the same 30 fixture messages
//! signed in order, deterministic signing, every signature verified outside
//! the timer.
use slh_dsa::*;
use signature::Keypair;
use std::time::Instant;

fn run<P: ParameterSet + VerifyingKeyLen>() {
    // Seeds are n bytes: 16 for the 128-bit sets, 24 for the 192-bit sets.
    let n = if P::NAME.contains("128") { 16 } else { 24 };
    let (sk_seed, sk_prf, pk_seed) = (vec![1u8; n], vec![2u8; n], vec![3u8; n]);
    let start = Instant::now();
    let sk = SigningKey::<P>::slh_keygen_internal(&sk_seed, &sk_prf, &pk_seed);
    let setup = start.elapsed().as_secs_f64();
    let vk = sk.verifying_key();
    for number in 130u32..160 {
        let mut message = b"ZPQ-SHA2-160 fixture message no.".to_vec();
        message.extend(number.to_be_bytes());
        let start = Instant::now();
        let sig = sk.try_sign_with_context(&message, &[], None).unwrap();
        let signing = start.elapsed().as_secs_f64();
        assert!(vk.try_verify_with_context(&message, &[], &sig).is_ok());
        println!("{},{number},{setup:.6},{signing:.6},{}", P::NAME, sig.to_bytes().len());
    }
}

fn main() {
    println!("set,message,setup_s,sign_s,signature_bytes");
    run::<Sha2_128f>();
    run::<Sha2_128s>();
    run::<Sha2_192f>();
    run::<Sha2_192s>();
}
