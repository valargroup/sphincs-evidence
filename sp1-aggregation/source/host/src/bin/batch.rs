use serde_json::json;
use sha2::{Digest, Sha256};
use sp1_sdk::blocking::{prelude::*, ProverClient};
use std::{env, fs, path::Path, time::Instant};

fn statements(records: &[Vec<u8>]) -> [u8; 32] {
    let mut digest = Sha256::new()
        .chain_update(b"Zcash/PQ-batch-PoC/v1")
        .chain_update(u32::try_from(records.len()).unwrap().to_be_bytes());
    for record in records {
        digest.update(&record[..85]);
    }
    digest.finalize().into()
}

fn main() {
    let args: Vec<_> = env::args().collect();
    let elf = Elf::from(fs::read(&args[1]).unwrap());
    let directory = Path::new(&args[2]);
    let base: u8 = args[3].parse().unwrap();
    let count: u32 = args[4].parse().unwrap();
    assert!(count > 0);
    let records: Vec<_> = (0..count)
        .map(|i| {
            let record = fs::read(directory.join(format!("{i}-{base}.bin"))).unwrap();
            assert_eq!(record[0], base);
            record
        })
        .collect();
    let mut stdin = SP1Stdin::new();
    stdin.write(&count);
    for record in &records {
        stdin.write_slice(record);
    }
    let client = ProverClient::builder().cpu().build();
    let start = Instant::now();
    let pk = client.setup(elf).unwrap();
    let setup_s = start.elapsed().as_secs_f64();
    let start = Instant::now();
    let proof = client.prove(&pk, stdin).compressed().run().unwrap();
    let prove_s = start.elapsed().as_secs_f64();
    let encoded = bincode::serialize(&proof).unwrap();
    let start = Instant::now();
    let decoded: SP1ProofWithPublicValues = bincode::deserialize(&encoded).unwrap();
    client.verify(&decoded, pk.verifying_key(), None).unwrap();
    assert_eq!(decoded.public_values.as_slice(), &statements(&records));
    let verify_s = start.elapsed().as_secs_f64();
    let signature_bytes: usize = records.iter().map(|r| r.len() - 85).sum();
    println!(
        "{}",
        json!({ "base":base, "count":count, "proof_bytes":encoded.len(),
        "signature_bytes":signature_bytes,"prove_s":prove_s,"setup_s":setup_s,"verify_s":verify_s,
        "guest_vk":pk.verifying_key().bytes32(),"statement_digest_sha256":format!("{:x}", Sha256::digest(decoded.public_values.as_slice())) })
    );
}

#[cfg(test)]
mod tests {
    use super::*;

    fn stream(records: &[Vec<u8>], declared: u32) -> SP1Stdin {
        let mut stdin = SP1Stdin::new();
        stdin.write(&declared);
        for record in records {
            stdin.write_slice(record);
        }
        stdin
    }

    // Run with BATCH_ELF and VECTOR_DIR pointing to the built guest and generated fixtures.
    #[test]
    #[ignore = "requires the compiled batch guest and two signed vectors"]
    fn ordered_statements_and_invalid_members() {
        let elf = Elf::from(fs::read(env::var("BATCH_ELF").unwrap()).unwrap());
        let dir = env::var("VECTOR_DIR").unwrap();
        let mut records: Vec<_> = ["0-8.bin", "1-4.bin"]
            .iter()
            .map(|name| fs::read(Path::new(&dir).join(name)).unwrap())
            .collect();
        let client = ProverClient::builder().light().build();
        let execute =
            |members: &[Vec<u8>], n| client.execute(elf.clone(), stream(members, n)).run();
        let (result, _) = execute(&records, 2).unwrap();
        assert_eq!(result.as_slice(), &statements(&records));
        records.reverse();
        let (reordered, _) = execute(&records, 2).unwrap();
        assert_eq!(reordered.as_slice(), &statements(&records));
        assert_ne!(reordered.as_slice(), result.as_slice());
        let (short, _) = execute(&records[..1], 1).unwrap();
        assert_ne!(short.as_slice(), result.as_slice());
        let rejects = |members: &[Vec<u8>], n| {
            let (values, report) = execute(members, n).unwrap();
            assert_ne!(report.exit_code, 0);
            assert!(values.as_slice().is_empty());
        };
        rejects(&[], 0);
        for i in [0, 1] {
            let mut invalid = records.clone();
            let last = invalid[i].last_mut().unwrap();
            *last ^= 1;
            rejects(&invalid, 2);
        }
    }
}
