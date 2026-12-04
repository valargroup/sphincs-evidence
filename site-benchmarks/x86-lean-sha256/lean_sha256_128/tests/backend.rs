#[test]
fn equal_size_sha256_signature_is_bound_to_the_message() {
    use lean_sha256_128::{key_gen, sign, verify};
    let seed = [1; 32];
    let key = key_gen(&seed);
    let sig = sign(&seed, &[2; 32]);
    assert_eq!(sig.to_bytes().len(), 7740);
    assert!(verify(&key, &[2; 32], &sig));
    assert!(!verify(&key, &[3; 32], &sig));
}
