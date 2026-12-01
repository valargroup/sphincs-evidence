use slh_dsa::{ParameterSet, Sha2_128f, Sha2_128s, SigningKey};
use slh_dsa::signature::{Keypair, Signer, Verifier};
use std::time::Instant;

fn measure<P: ParameterSet>(key: &SigningKey<P>, msg: &[u8], index: u32) {
    let start = Instant::now();
    let signature = key.try_sign(msg).expect("signing");
    let elapsed = start.elapsed();
    key.verifying_key().verify(msg, &signature).expect("verification");
    if index > 0 {
        println!("{},{},{},{}", P::NAME, index, elapsed.as_nanos(), signature.to_bytes().len());
    }
}

fn main() {
    // Fixed public test inputs. Nothing generated here is used to authorize funds.
    let fast = SigningKey::<Sha2_128f>::slh_keygen_internal(&[1; 16], &[2; 16], &[3; 16]);
    let small = SigningKey::<Sha2_128s>::slh_keygen_internal(&[1; 16], &[2; 16], &[3; 16]);
    println!("profile,sample,signing_ns,signature_bytes");
    for index in 0_u32..=30 {
        let mut msg = [0_u8; 32];
        msg[..4].copy_from_slice(&index.to_be_bytes());
        if index % 2 == 0 {
            measure(&fast, &msg, index);
            measure(&small, &msg, index);
        } else {
            measure(&small, &msg, index);
            measure(&fast, &msg, index);
        }
    }
}
