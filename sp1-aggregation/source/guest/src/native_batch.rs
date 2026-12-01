//! Compare the CPU cost of checking the same authorizations directly.
use std::{env, fs, hint::black_box, path::Path, time::Instant};

#[test]
#[ignore = "requires benchmark signatures in VECTOR_DIR"]
fn direct_verification() {
    let directory = env::var("VECTOR_DIR").unwrap();
    let count = env::var("BATCH_COUNT").unwrap().parse::<usize>().unwrap();
    for base in [4, 8] {
        let records: Vec<_> = (0..count)
            .map(|i| fs::read(Path::new(&directory).join(format!("{i}-{base}.bin"))).unwrap())
            .collect();
        // Warm up and check all inputs before collecting samples.
        assert!(records.iter().all(|r| super::verify(r)));
        for round in 0..15 {
            let start = Instant::now();
            for record in &records {
                assert!(super::verify(black_box(record)));
            }
            println!(
                "direct,{base},{count},{round},{}",
                start.elapsed().as_nanos()
            );
        }
    }
}
