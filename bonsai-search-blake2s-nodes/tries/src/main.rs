// Replays the regular fixture key zero on messages 130..139 with the reference signer's
// trace feature and prints tries and hash-call counts as CSV. Checks each signature
// against the checked-in vector.
// Usage: tries <path to the vectors directory of a Bonsai checkout>
use std::time::Instant;
use zpq_blake2_160::{trace, verify, KeyMode, SigningKey};
fn main() {
    let vectors = std::env::args().nth(1).expect("usage: tries <bonsai checkout>/vectors");
    let counter = 0u32.to_le_bytes();
    let seeds: [[u8; 20]; 3] = [5u8, 6, 7].map(|role| {
        core::array::from_fn(|i| (role ^ 0xc0) ^ counter[i % 4] ^ (i as u8).wrapping_mul(29))
    });
    let start = Instant::now();
    let mut clock = || start.elapsed().as_nanos() as u64;
    trace::reset();
    let (key, kg) = SigningKey::from_seeds_traced(KeyMode::Regular, seeds[0], seeds[1], seeds[2], &mut clock);
    let c = trace::counts();
    println!("# keygen f={} h={} t={} t_blocks={} digits={} md={} leaves_ns={} merkle_ns={} pruned_ns={}", c.f, c.h, c.t, c.t_blocks, c.digits, c.message_digests, kg.top.leaves_ns, kg.top.merkle_ns, kg.top.pruned_ns);
    println!("message,match,rand_tries,w0,w1,w2,sign_f,sign_h,sign_t,sign_tblocks,sign_digits,sign_md,ver_f,ver_h,ver_t,ver_tblocks,ver_digits,ver_md,rand_ns,fors_ns,search_ns,chains_ns,lower_ns,paths_ns");
    for n in 130u32..140 {
        let mut m = b"ZPQ-B2SB-160 fixture message no.".to_vec();
        m.extend(n.to_be_bytes());
        trace::reset();
        let (sig, t) = key.sign_traced(&m, &mut clock);
        let s = trace::counts();
        trace::reset();
        assert!(verify(&key.public_key(), &m, &sig));
        let v = trace::counts();
        let disk = std::fs::read(format!("{vectors}/{n}.sig")).unwrap();
        let lower: u64 = t.lower_trees.iter().map(|x| x.leaves_ns + x.merkle_ns + x.pruned_ns).sum();
        println!("{n},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{}", disk == sig.to_vec(), t.randomizer_tries, t.wots_tries[0], t.wots_tries[1], t.wots_tries[2], s.f, s.h, s.t, s.t_blocks, s.digits, s.message_digests, v.f, v.h, v.t, v.t_blocks, v.digits, v.message_digests, t.randomizer_ns, t.fors_ns, t.wots_search_ns.iter().sum::<u64>(), t.wots_chains_ns.iter().sum::<u64>(), lower, t.paths_ns);
    }
}
