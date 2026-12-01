use sp1_sdk::blocking::{prelude::*, ProverClient};
use std::{env, fs, time::Instant};
use serde_json::json;

fn main() {
    let args: Vec<_> = env::args().collect();
    let elf = Elf::from(fs::read(&args[1]).unwrap());
    let input = fs::read(&args[2]).unwrap();
    let client = ProverClient::builder().cpu().build();
    let mut stdin = SP1Stdin::new();
    stdin.write_slice(&input);
    let (values, report) = client.execute(elf.clone(), stdin.clone()).run().unwrap();
    assert_eq!(values.as_slice(), &input[..85]);
    let setup = Instant::now();
    let pk = client.setup(elf).unwrap();
    let setup_s = setup.elapsed().as_secs_f64();
    let start = Instant::now();
    let proof = client.prove(&pk, stdin).core().run().unwrap();
    let prove_s = start.elapsed().as_secs_f64();
    let start = Instant::now();
    client.verify(&proof, pk.verifying_key(), None).unwrap();
    assert_eq!(proof.public_values.as_slice(), &input[..85]);
    let verify_s = start.elapsed().as_secs_f64();
    println!("{}", json!({"setup_s":setup_s,"prove_s":prove_s,"verify_s":verify_s,
        "proof_bytes":bincode::serialized_size(&proof).unwrap(),"cycles":report.total_instruction_count(),
        "syscalls":format!("{:?}",report.syscall_counts)}));
}
