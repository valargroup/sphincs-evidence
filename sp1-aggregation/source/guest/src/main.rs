#![cfg_attr(target_os = "zkvm", no_main)]
use sha2::{Digest, Sha256, Sha512};

#[cfg(target_os = "zkvm")]
sp1_zkvm::entrypoint!(main);

const N: usize = 24;
type Node = [u8; N];

fn address(layer: u8, tree: u32, kind: u8, first: u32, second: u32, third: u32) -> [u8; 22] {
    let mut a = [0; 22];
    a[0] = layer;
    a[1..9].copy_from_slice(&(tree as u64).to_be_bytes());
    a[9] = kind;
    a[10..14].copy_from_slice(&first.to_be_bytes());
    a[14..18].copy_from_slice(&second.to_be_bytes());
    a[18..].copy_from_slice(&third.to_be_bytes());
    a
}

fn bits(bytes: &[u8], start: usize, length: usize) -> u32 {
    (start..start+length).fold(0, |v, i| (v << 1) | u32::from((bytes[i / 8] >> (7-i%8)) & 1))
}

fn take<'a>(sig: &mut &'a [u8], n: usize) -> &'a [u8] {
    let (head, tail) = sig.split_at(n);
    *sig = tail;
    head
}

fn verify(input: &[u8]) -> bool {
    if input.len() < 85 { return false; }
    let (width, target, size) = match input[0] {
        8 => (3, 269, 11200),
        4 => (2, 144, 14272),
        _ => return false,
    };
    let pk = &input[1..49];
    let seed = &pk[..N];
    let mut sig = &input[85..];
    if sig.len() != size { return false; }

    let mut seed_block = [0; 128];
    seed_block[..N].copy_from_slice(seed);
    let prefix256 = Sha256::new().chain_update(&seed_block[..64]);
    let prefix512 = Sha512::new().chain_update(seed_block);
    let short = |a: [u8;22], v: &[u8]| -> Node {
        prefix256.clone().chain_update(a).chain_update(v).finalize()[..N].try_into().unwrap()
    };
    let long = |a: [u8;22], v: &[u8], w: &[u8]| -> Node {
        prefix512.clone().chain_update(a).chain_update(v).chain_update(w).finalize()[..N].try_into().unwrap()
    };
    let randomizer = take(&mut sig, N);
    let inner = Sha512::new().chain_update(randomizer).chain_update(pk)
        .chain_update(b"M-Balanced/FORS+C/v1").chain_update(&input[49..85]).finalize();
    let digest = Sha512::new().chain_update(randomizer).chain_update(seed)
        .chain_update(inner).chain_update([0;4]).finalize();
    if bits(&digest, 162, 8) != 0 {return false;}
    let mut index = bits(&digest, 170, 29);
    let (tree, leaf) = (index >> 6, index & 63);
    let mut roots = Vec::with_capacity(18*N);
    for t in 0..18 {
        let mut pos = t as u32 * 512 + bits(&digest, t*9, 9);
        let mut value = short(address(0,tree,3,leaf,0,pos),take(&mut sig,N));
        for h in 1..=9 {
            let sibling = take(&mut sig,N);
            let a = address(0,tree,3,leaf,h,pos>>1);
            value = if pos & 1 == 0 {long(a,&value,sibling)} else {long(a,sibling,&value)};
            pos >>= 1;
        }
        roots.extend(value);
    }
    let mut value = long(address(0,tree,4,leaf,0,0),&roots,&[]);
    for (layer,(height,retained)) in [(6,6),(6,6),(6,5),(11,8)].into_iter().enumerate() {
        let tree = index >> height;
        let mut leaf = index & ((1 << height)-1);
        if leaf >= 1 << retained {return false;}
        let layer = layer as u8;
        let digits = Sha256::new().chain_update(b"M-Balanced/WOTS+C/v1").chain_update(seed)
            .chain_update(address(layer,tree,0,leaf,0,0)).chain_update(value)
            .chain_update(take(&mut sig,4)).finalize();
        let mut sum = 0;
        let mut ends = Vec::with_capacity(192/width*N);
        for j in 0..192/width {
            let digit = bits(&digits,j*width,width);
            sum += digit;
            let mut node: Node = take(&mut sig,N).try_into().unwrap();
            for step in digit..u32::from(input[0]-1) {
                node = short(address(layer,tree,0,leaf,j as u32,step),&node);
            }
            ends.extend(node);
        }
        if sum != target {return false;}
        value = long(address(layer,tree,1,leaf,0,0),&ends,&[]);
        for h in 1..=height {
            let sibling = take(&mut sig,N);
            let a = address(layer,tree,2,0,h,leaf>>1);
            value = if leaf & 1 == 0 {long(a,&value,sibling)} else {long(a,sibling,&value)};
            leaf >>= 1;
        }
        index = tree;
    }
    sig.is_empty() && value == pk[N..]
}

#[cfg(all(target_os = "zkvm", not(feature = "batch")))]
fn main() {
    let input = sp1_zkvm::io::read_vec();
    assert!(verify(&input));
    sp1_zkvm::io::commit_slice(&input[..85]);
}

#[cfg(not(target_os = "zkvm"))]
fn main() {
    for file in std::env::args().skip(1) {
        let mut v = std::fs::read(file).unwrap();
        assert!(verify(&v));
        for i in [0, 1, 25, 49, 84, 85, 109, v.len()-1] {
            v[i] ^= 1;
            assert!(!verify(&v));
            v[i] ^= 1;
        }
        assert!(!verify(&v[..v.len()-1]));
    }
}

/// Bind the count and each fixed-width statement in transaction order.
#[cfg(all(target_os = "zkvm", feature = "batch"))]
fn main() {
    let count: u32 = sp1_zkvm::io::read();
    assert!(count > 0);
    let mut digest = Sha256::new()
        .chain_update(b"Zcash/PQ-batch-PoC/v1")
        .chain_update(count.to_be_bytes());
    for _ in 0..count {
        let input = sp1_zkvm::io::read_vec();
        assert!(verify(&input));
        digest.update(&input[..85]);
    }
    sp1_zkvm::io::commit_slice(&digest.finalize());
}

#[cfg(all(test, not(target_os = "zkvm")))]
mod native_batch;
