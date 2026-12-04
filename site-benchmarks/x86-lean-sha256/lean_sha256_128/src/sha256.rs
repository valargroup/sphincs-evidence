//! Same incremental interface and prefix bytes as the upstream hash backend.
use sha2::{Digest, Sha256};

#[derive(Default, Clone)]
pub struct Hasher(Sha256);
impl Hasher {
    pub fn new() -> Self {
        Self::default()
    }
    pub fn update(&mut self, data: &[u8]) -> &mut Self {
        self.0.update(data);
        self
    }
    pub fn finalize(&self) -> [u8; 32] {
        self.0.clone().finalize().into()
    }
}
pub fn prefixed_hasher(seed: &[u8], address: &[u8]) -> Hasher {
    let mut hash = Hasher::new();
    hash.update(seed).update(address);
    hash
}
