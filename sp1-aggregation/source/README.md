# STARK signature verification benchmark

The guest verifies one pruned mixed-SHA-2 signature using the Ledger benchmark's Fast B FORS 18×9 parameters at e7c8f97. Input starts with a one-byte Winternitz base, a 48-byte public key, and the 32-byte benchmark message plus its four-byte big-endian round number. The remaining bytes are the signature. The guest commits the first 85 bytes after reconstructing the public root. The host verifies the proof against the guest program and checks these public bytes against the statement. A relying party must likewise supply the expected public statement.

Both variants retain top-down heights 8,5,6,6 within nominal heights 11,6,6,6. WOTS+C uses 64 base-8 digits summing to 269 or 96 base-4 digits summing to 144. The signer regenerates the full authentication paths, including the surrogate nodes above retained heights, from public benchmark seeds. The generator checks every resulting signature with the repository's Python host verifier. These seeds are exclusively for testing.

## Reproduce on Apple Silicon

Use a Rust host toolchain, protoc, OpenSSL 3, and cargo-prove v6.10.0 with its matching succinct toolchain. The measured host used macOS process resource reporting. Run the following from the repository root with a fresh output directory outside the checkout.

```sh
SRC="$PWD/stark"
OUT="$(mktemp -d)"
"$SRC/build.sh" "$OUT"
cd "$OUT"
python3 "$SRC/vectors.py" "$OUT/vectors"
cargo +stable run --release --locked --manifest-path "$SRC/guest/Cargo.toml" -- "$OUT"/vectors/*.bin
python3 "$SRC/count.py" "$(brew --prefix openssl@3)/lib/libcrypto.dylib" "$OUT"/vectors/*.bin > counts.jsonl
python3 "$SRC/sample.py" "$OUT/host-target/release/stark-verifier-bench" "$OUT/signature.elf" "$OUT/vectors" "$OUT/pairs.jsonl"
```

The native guest entry point checks each valid signature and rejects changes to the profile, public key, message, round, signature, or length. The compression counter replays the independent Python verifier with OpenSSL's single-block transforms and verifies the recovered root. Counts include the two seeded states and SHA padding. They exclude proof-system hashing.

Each sample starts a fresh local CPU prover, executes the guest to collect its instruction and syscall report, times program-key setup, generates an SP1 core proof, verifies it, and checks the public bytes. Proof size is the serialized proof with public values. Peak RSS covers the whole sample process, including initialization, execution, proving, and verification. Timing excludes vector generation, compilation, and serialization. There is one pilot pair followed by five measured pairs, alternating order. Rayon and Tokio each use eight threads, with one SP1 core worker.

The guest pins RustCrypto sha2 0.10.9 at e48b656. SHA-256 uses SP1 extend and compress syscalls; SHA-512 uses RV64 software. SP1 6.10.0 uses KoalaBear with a degree-four binomial extension, a Poseidon2 challenger, and the default core FRI settings (4× blowup, 16 proof-of-work bits, SDK target of 100 bits). The timing is specific to these settings.

## Aggregate a batch into one STARK

The batch guest runs the same signature verifier once per input. It commits a SHA-256 digest of a domain tag, the big-endian count, and the ordered 85-byte public statements. The node must reconstruct those statements from the transactions and spent outputs it intends to authorize. A successful proof for a subset or a different order yields a different digest. The host checks successful guest termination through SP1 and compares the public digest to an independently computed expected value.

The host requests SP1's recursively compressed proof. Timing includes the core proofs and their recursive compression. Verification timing includes decoding the serialized proof, checking it against the batch guest key, reconstructing the statement digest, and comparing the digest. Vector generation, program-key setup, and transaction parsing are outside both timers. The guest supports mixed profiles. Performance samples use homogeneous batches so the two choices can be compared directly.

This is a proposed byte accounting for an aggregate witness, before any consensus format has been chosen. Assume the profile, authorized key, signed message, count and order can be derived from transaction data common to both alternatives, and the protocol pins the guest verification key. Charge a CompactSize length for each raw signature, or one CompactSize length for the complete serialized SP1 proof with its public digest. For base 8 the raw cost is 11,203 bytes per authorization; for base 4 it is 14,275. A proof of P bytes wins once the removed signatures occupy strictly more than P plus its length prefix. If the aggregate needs extra indices, public key data, or a separate count on chain, charge those additional bytes to the aggregate. The JSON output includes the unframed sizes for recalculating other encodings.

Build the batch guest outside the Ledger checkout. The sample command generates any missing reproducible signatures, proves the batch, verifies the serialized bytes, and appends one observation to the specified output file.

```sh
SRC="$PWD/stark"
OUT="$(mktemp -d)"
"$SRC/build.sh" "$OUT" batch
cd "$OUT"
python3 "$SRC/batch_sample.py" "$OUT/host-target/release/batch" "$OUT/batch.elf" "$OUT/vectors" "$OUT/batches.jsonl" 8 2
python3 "$SRC/batch_sample.py" "$OUT/host-target/release/batch" "$OUT/batch.elf" "$OUT/vectors" "$OUT/batches.jsonl" 4 2
BATCH_ELF="$OUT/batch.elf" VECTOR_DIR="$OUT/vectors" cargo +stable test --release --locked --manifest-path "$SRC/host/Cargo.toml" --bin batch -- --ignored
```

For each base, use the two-signature proof size to pick a candidate batch size. Measure it and the neighboring count and check the sign of the byte savings. Proof size can depend on SP1's final recursive proof shape. Report the adjacent observed crossover and any size-model assumptions separately. Compare proving costs at the same count. The timer runs on a general-purpose workstation, so a single sample is an observation of cost, not a precise speed ranking.

To time direct verification, run the native guest test below from the external build directory. It loads the same 90 records, checks every signature, and measures 15 warm single-threaded passes per base. Times are nanoseconds per complete batch. The pinned RustCrypto build uses its default native backends. This measures signature verification with inputs already in memory and excludes transaction parsing.
```sh
VECTOR_DIR="$OUT/vectors" BATCH_COUNT=90 cargo +stable test --release --locked --manifest-path "$SRC/guest/Cargo.toml" -- --ignored --nocapture
```
