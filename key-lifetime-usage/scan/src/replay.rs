use std::cell::RefCell;
use std::sync::Arc;

use anyhow::{Result, anyhow, ensure};
use rayon::prelude::*;
use secp256k1::{Message, PublicKey};
use sha2::{Digest, Sha256};
use zakura_chain::{
    parameters::NetworkUpgrade,
    serialization::{CompactSizeMessage, ZcashSerialize},
    transaction::{HashType, SigHasher, Transaction},
    transparent::{Input, Output},
};
use zcash_script::{
    interpreter::{CallbackTransactionSignatureChecker, Flags, SignatureChecker},
    script::{Code, Raw},
    signature::Decoded,
};

pub struct Signature {
    pub key: [u8; 33],
    pub id: [u8; 32],
}

enum Sighashes<'a> {
    Sprout(&'a Transaction),
    Overwinter(SigHasher),
    Zip244(SigHasher),
}

impl Sighashes<'_> {
    fn digest(&self, outputs: usize, index: usize, script: &[u8], mode: u8) -> Option<[u8; 32]> {
        match self {
            Self::Sprout(tx) => sprout_digest(tx, index, script, mode).expect("in-memory writing"),
            Self::Overwinter(cache) => {
                Some(cache.sighash_v4_raw(mode, Some((index, script.to_vec()))).0)
            }
            Self::Zip244(cache) => {
                if !matches!(mode, 1..=3 | 0x81..=0x83) || (mode & 3 == 3 && index >= outputs) {
                    return None;
                }
                Some(
                    cache
                        .sighash(
                            HashType::from_bits(mode.into()).expect("canonical hash type"),
                            Some((index, script.to_vec())),
                        )
                        .0,
                )
            }
        }
    }
}

struct RecordingChecker<'a> {
    digest: &'a dyn Fn(&[u8], u8) -> Option<[u8; 32]>,
    lock_time: i64,
    is_final: bool,
    signatures: RefCell<Vec<Signature>>,
}

impl SignatureChecker for RecordingChecker<'_> {
    fn check_sig(&self, decoded: &Decoded, raw_key: &[u8], script: &Code) -> bool {
        let Ok(key) = PublicKey::from_slice(raw_key) else {
            return false;
        };
        let mode = decoded.sighash_type().raw_bits() as u8;
        let Some(digest) = (self.digest)(&script.0, mode) else {
            return false;
        };
        let mut signature = *decoded.sig();
        signature.normalize_s();
        if secp256k1::ecdsa::verify(&signature, Message::from_digest(digest), &key).is_err() {
            return false;
        }
        let mut identifier = Sha256::new();
        identifier.update(digest);
        identifier.update(signature.serialize_compact());
        self.signatures.borrow_mut().push(Signature {
            key: key.serialize(),
            id: identifier.finalize().into(),
        });
        true
    }

    fn check_lock_time(&self, lock_time: i64) -> bool {
        CallbackTransactionSignatureChecker {
            sighash: &|_, _| None,
            lock_time: self.lock_time,
            is_final: self.is_final,
        }
        .check_lock_time(lock_time)
    }
}

pub fn transaction(
    tx: &Transaction,
    upgrade: NetworkUpgrade,
    previous: Arc<Vec<Output>>,
) -> Result<Vec<Result<Vec<Signature>>>> {
    let hashes = if tx.version() < 3 {
        Sighashes::Sprout(tx)
    } else if tx.version() < 5 {
        Sighashes::Overwinter(tx.sighasher(upgrade, previous.clone())?)
    } else {
        Sighashes::Zip244(tx.sighasher(upgrade, previous.clone())?)
    };
    let flags = Flags::P2SH | Flags::CHECKLOCKTIMEVERIFY;
    ensure!(
        tx.inputs().len() == previous.len(),
        "previous outputs must match all inputs"
    );
    let replay_input = |(index, (input, output)): (usize, (&Input, &Output))| {
        let Input::PrevOut {
            unlock_script,
            sequence,
            ..
        } = input
        else {
            return Err(anyhow!("coinbase input in spend"));
        };
        let digest = |script: &[u8], mode| hashes.digest(tx.outputs().len(), index, script, mode);
        let checker = RecordingChecker {
            digest: &digest,
            lock_time: tx.raw_lock_time().into(),
            is_final: *sequence == u32::MAX,
            signatures: RefCell::default(),
        };
        let raw = Raw::from_raw_parts(
            unlock_script.as_raw_bytes().to_vec(),
            output.lock_script.as_raw_bytes().to_vec(),
        );
        match raw.eval(flags, &checker) {
            Ok(true) => Ok(checker.signatures.into_inner()),
            Ok(false) => Err(anyhow!("script evaluated to false")),
            Err(error) => Err(anyhow!("script replay: {error:?}")),
        }
    };
    let results = if previous.len() >= 16 {
        tx.inputs()
            .par_iter()
            .zip(previous.par_iter())
            .enumerate()
            .map(replay_input)
            .collect()
    } else {
        tx.inputs()
            .iter()
            .zip(previous.iter())
            .enumerate()
            .map(replay_input)
            .collect()
    };
    Ok(results)
}

// The pre-Overwinter transaction signing serialization is defined by
// zcashd's CTransactionSignatureSerializer. The modern Zakura sighasher
// delegates to librustzcash, which does not implement this older format.
pub fn sprout_digest(
    tx: &Transaction,
    index: usize,
    script: &[u8],
    mode: u8,
) -> std::io::Result<Option<[u8; 32]>> {
    let anyone = mode & 0x80 != 0;
    let single = mode & 0x1f == 3;
    let none = mode & 0x1f == 2;
    if index >= tx.inputs().len() || (single && index >= tx.outputs().len()) {
        return Ok(None);
    }

    let mut preimage = tx.version().to_le_bytes().to_vec();
    let input_range = if anyone {
        index..index + 1
    } else {
        0..tx.inputs().len()
    };
    length(&mut preimage, input_range.len())?;
    for i in input_range {
        let Input::PrevOut {
            outpoint, sequence, ..
        } = &tx.inputs()[i]
        else {
            return Ok(None);
        };
        outpoint.zcash_serialize(&mut preimage)?;
        if i == index {
            length(&mut preimage, script.len())?;
            preimage.extend_from_slice(script);
        } else {
            preimage.push(0);
        }
        let sequence = if i != index && (single || none) {
            0
        } else {
            *sequence
        };
        preimage.extend(sequence.to_le_bytes());
    }

    let output_count = if none {
        0
    } else if single {
        index + 1
    } else {
        tx.outputs().len()
    };
    length(&mut preimage, output_count)?;
    for (i, output) in tx.outputs()[..output_count].iter().enumerate() {
        if single && i != index {
            preimage.extend((-1_i64).to_le_bytes());
            preimage.push(0);
        } else {
            output.zcash_serialize(&mut preimage)?;
        }
    }

    preimage.extend(tx.raw_lock_time().to_le_bytes());
    if let Transaction::V2 { joinsplit_data, .. } = tx {
        if let Some(joinsplits) = joinsplit_data {
            joinsplits.zcash_serialize(&mut preimage)?;
            let len = preimage.len();
            preimage[len - 64..].fill(0);
        } else {
            preimage.push(0);
        }
    }
    preimage.extend(u32::from(mode).to_le_bytes());
    Ok(Some(Sha256::digest(Sha256::digest(preimage)).into()))
}

fn length(bytes: &mut Vec<u8>, n: usize) -> std::io::Result<()> {
    CompactSizeMessage::try_from(n)
        .map_err(std::io::Error::other)?
        .zcash_serialize(bytes)
}

#[cfg(test)]
mod tests {
    use ripemd::Ripemd160;
    use secp256k1::{SecretKey, ecdsa};
    use zakura_chain::{
        transaction::{Hash, LockTime},
        transparent::{OutPoint, Script},
    };

    use super::*;

    fn push(target: &mut Vec<u8>, bytes: &[u8]) {
        if bytes.len() > 75 {
            target.push(0x4c);
        }
        target.push(bytes.len() as u8);
        target.extend_from_slice(bytes);
    }

    fn spends() -> Transaction {
        Transaction::V1 {
            inputs: vec![Input::PrevOut {
                outpoint: OutPoint {
                    hash: Hash([9; 32]),
                    index: 3,
                },
                unlock_script: Script::new(&[]),
                sequence: u32::MAX,
            }],
            outputs: vec![],
            lock_time: LockTime::unlocked(),
        }
    }

    fn output(script: &[u8]) -> Output {
        Output::new(1_i64.try_into().unwrap(), Script::new(script))
    }

    fn signature(tx: &Transaction, script: &[u8], secret: &SecretKey, mode: u8) -> Vec<u8> {
        let digest = sprout_digest(tx, 0, script, mode).unwrap().unwrap();
        let mut encoded = ecdsa::sign(Message::from_digest(digest), secret)
            .serialize_der()
            .to_vec();
        encoded.push(mode);
        encoded
    }

    fn set_unlock(tx: &mut Transaction, script: &[u8]) {
        let Transaction::V1 { inputs, .. } = tx else {
            unreachable!();
        };
        let Input::PrevOut { unlock_script, .. } = &mut inputs[0] else {
            unreachable!();
        };
        *unlock_script = Script::new(script);
    }

    fn signed_p2pkh(tx: &mut Transaction, key: &SecretKey, encoded_key: &[u8], mode: u8) -> Output {
        let mut lock = vec![0x76, 0xa9, 20];
        lock.extend(Ripemd160::digest(Sha256::digest(encoded_key)));
        lock.extend([0x88, 0xac]);
        let mut unlock = Vec::new();
        push(&mut unlock, &signature(tx, &lock, key, mode));
        push(&mut unlock, encoded_key);
        set_unlock(tx, &unlock);
        output(&lock)
    }

    fn successful_signatures(tx: &Transaction, previous: Output) -> Vec<Signature> {
        transaction(
            tx,
            NetworkUpgrade::BeforeOverwinter,
            Arc::new(vec![previous]),
        )
        .unwrap()
        .pop()
        .unwrap()
        .unwrap()
    }

    #[test]
    fn standard_spends_normalize_both_public_key_encodings() {
        let secret = SecretKey::from_secret_bytes([1; 32]).unwrap();
        let public = PublicKey::from_secret_key(&secret);
        let mut tx = spends();
        let compressed = signed_p2pkh(&mut tx, &secret, &public.serialize(), 1);
        let compressed = successful_signatures(&tx, compressed);
        let uncompressed = signed_p2pkh(&mut tx, &secret, &public.serialize_uncompressed(), 1);
        let uncompressed = successful_signatures(&tx, uncompressed);
        assert_eq!(compressed.len(), 1);
        assert_eq!(uncompressed.len(), 1);
        assert_eq!(compressed[0].key, public.serialize());
        assert_eq!(uncompressed[0].key, public.serialize());
        assert_ne!(compressed[0].id, uncompressed[0].id);
    }

    #[test]
    fn multisig_counts_the_two_keys_that_actually_signed() {
        let keys = [1, 2, 3].map(|byte| SecretKey::from_secret_bytes([byte; 32]).unwrap());
        let public = keys
            .each_ref()
            .map(|key| PublicKey::from_secret_key(key).serialize());
        let mut redeem = vec![0x52];
        for key in &public {
            push(&mut redeem, key);
        }
        redeem.extend([0x53, 0xae]);
        let mut lock = vec![0xa9, 20];
        lock.extend(Ripemd160::digest(Sha256::digest(&redeem)));
        lock.push(0x87);
        let mut tx = spends();
        let mut unlock = vec![0x00];
        for index in [0, 2] {
            push(&mut unlock, &signature(&tx, &redeem, &keys[index], 1));
        }
        push(&mut unlock, &redeem);
        set_unlock(&mut tx, &unlock);
        let mut recorded: Vec<_> = successful_signatures(&tx, output(&lock))
            .into_iter()
            .map(|signature| signature.key)
            .collect();
        recorded.sort_unstable();
        let mut expected = [public[0], public[2]];
        expected.sort_unstable();
        assert_eq!(recorded, expected);
    }

    #[test]
    fn large_multi_input_spend_preserves_input_order() {
        let secret = SecretKey::from_secret_bytes([4; 32]).unwrap();
        let public = PublicKey::from_secret_key(&secret);
        let mut lock = vec![33];
        lock.extend(public.serialize());
        lock.push(0xac);
        let mut tx = spends();
        let Transaction::V1 { inputs, .. } = &mut tx else {
            unreachable!();
        };
        inputs.clear();
        inputs.extend((0..32).map(|index| Input::PrevOut {
            outpoint: OutPoint {
                hash: Hash([9; 32]),
                index,
            },
            unlock_script: Script::new(&[]),
            sequence: u32::MAX,
        }));
        let mut expected = Vec::new();
        for index in 0..tx.inputs().len() {
            let digest = sprout_digest(&tx, index, &lock, 0x82).unwrap().unwrap();
            let signature = ecdsa::sign(Message::from_digest(digest), &secret);
            let mut identifier = Sha256::new();
            identifier.update(digest);
            identifier.update(signature.serialize_compact());
            expected.push(<[u8; 32]>::from(identifier.finalize()));
            let mut encoded = signature.serialize_der().to_vec();
            encoded.push(0x82);
            let mut unlock = Vec::new();
            push(&mut unlock, &encoded);
            let Transaction::V1 { inputs, .. } = &mut tx else {
                unreachable!();
            };
            let Input::PrevOut { unlock_script, .. } = &mut inputs[index] else {
                unreachable!();
            };
            *unlock_script = Script::new(&unlock);
        }
        let actual = transaction(
            &tx,
            NetworkUpgrade::BeforeOverwinter,
            Arc::new(vec![output(&lock); 32]),
        )
        .unwrap()
        .into_iter()
        .map(|item| item.unwrap()[0].id)
        .collect::<Vec<_>>();
        assert_eq!(actual, expected);
    }

    #[test]
    fn reused_signature_is_identified_consistently_across_transactions() {
        let secret = SecretKey::from_secret_bytes([1; 32]).unwrap();
        let public = PublicKey::from_secret_key(&secret);
        let mut one = spends();
        let previous = signed_p2pkh(&mut one, &secret, &public.serialize(), 2);
        let mut two = one.clone();
        let Transaction::V1 { outputs, .. } = &mut two else {
            unreachable!();
        };
        outputs.push(output(&[0x51]));
        assert_ne!(one.hash(), two.hash());
        let a = successful_signatures(&one, previous.clone());
        let b = successful_signatures(&two, previous);
        assert_eq!(a[0].id, b[0].id);
    }
}
