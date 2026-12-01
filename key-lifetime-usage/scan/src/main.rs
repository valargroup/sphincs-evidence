mod replay;

use std::{
    env,
    io::{self, BufReader, Read},
    path::Path,
    sync::Arc,
};

use anyhow::{Context, Result, bail, ensure};
use rusqlite::{Connection, OptionalExtension, Transaction, params};
use sha2::{Digest, Sha256};
use zakura_chain::{
    block::{Block, Height},
    parameters::{Network, NetworkUpgrade},
    serialization::{ZcashDeserialize, ZcashSerialize},
    transparent::{Input, Output, Script},
};

const SCHEMA: &str = "
CREATE TABLE IF NOT EXISTS blocks(
    height INTEGER PRIMARY KEY, hash BLOB NOT NULL, time INTEGER NOT NULL,
    bytes INTEGER NOT NULL, transactions INTEGER NOT NULL, inputs INTEGER NOT NULL,
    resolved INTEGER NOT NULL, replayed INTEGER NOT NULL, no_signature INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS outputs(
    tx BLOB NOT NULL, out INTEGER NOT NULL, value INTEGER NOT NULL,
    script BLOB NOT NULL, coinbase INTEGER, PRIMARY KEY (tx, out)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS coinbases(
    height INTEGER PRIMARY KEY, tx BLOB NOT NULL, tag BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS signatures(
    height INTEGER NOT NULL, tx BLOB NOT NULL, input INTEGER NOT NULL,
    key BLOB NOT NULL, signature BLOB NOT NULL, address TEXT,
    funded_at INTEGER, funded_output INTEGER, funded_value INTEGER,
    funding_address TEXT
);
CREATE TABLE IF NOT EXISTS compact_blocks(
    height INTEGER PRIMARY KEY, wire_bytes INTEGER NOT NULL, retained_transactions INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS failures(
    height INTEGER NOT NULL, tx BLOB NOT NULL, input INTEGER NOT NULL,
    version INTEGER NOT NULL, detail TEXT NOT NULL
);
";

fn main() -> Result<()> {
    let args: Vec<_> = env::args().skip(1).collect();
    match args.as_slice() {
        [command, path] if command == "scan" => scan(Path::new(path), io::stdin().lock()),
        [command] if command == "inspect" => inspect(io::stdin().lock()),
        [command, cutoff] if command == "protocol-recipients" => {
            protocol_recipients(cutoff.parse()?)
        }
        [command] if command == "verify-sample" => verify_sample(io::stdin().lock()),
        _ => bail!(
            "Usage: zcash-transparent-signature-study scan DATABASE | inspect | protocol-recipients HEIGHT | verify-sample"
        ),
    }
}

fn open_db(path: &Path) -> Result<Connection> {
    let db = Connection::open(path)?;
    db.execute_batch(
        "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;
        PRAGMA cache_size=-196608; PRAGMA temp_store=FILE;",
    )?;
    db.execute_batch(SCHEMA)?;
    Ok(db)
}

struct Frame {
    height: u32,
    bytes: Vec<u8>,
    omitted: Option<(u32, u32)>,
}

fn next_frame(input: &mut impl Read) -> Result<Option<Frame>> {
    let mut header = [0; 8];
    if input.read(&mut header[..1])? == 0 {
        return Ok(None);
    }
    input
        .read_exact(&mut header[1..])
        .context("truncated frame header")?;
    let height = u32::from_le_bytes(header[..4].try_into()?);
    let versioned_length = u32::from_le_bytes(header[4..].try_into()?);
    let compact = versioned_length & 0x80000000 != 0;
    let length = (versioned_length & 0x7fffffff) as usize;
    ensure!(
        (1..=64 * 1024 * 1024).contains(&length),
        "invalid block frame length {length}"
    );
    let mut raw = vec![0; length];
    input
        .read_exact(&mut raw)
        .with_context(|| format!("truncated block {height}"))?;
    let omitted = if compact {
        ensure!(raw.len() > 8, "truncated compact metadata at {height}");
        let original_size = u32::from_le_bytes(raw[..4].try_into()?);
        let original_transactions = u32::from_le_bytes(raw[4..8].try_into()?);
        ensure!(
            original_size as usize > raw.len() && original_transactions > 1,
            "invalid compact metadata at {height}"
        );
        raw.drain(..8);
        Some((original_size, original_transactions))
    } else {
        None
    };
    Ok(Some(Frame {
        height,
        bytes: raw,
        omitted,
    }))
}

fn decode(height: u32, raw: &[u8]) -> Result<Block> {
    let mut reader = raw;
    let block =
        Block::zcash_deserialize(&mut reader).with_context(|| format!("parse block {height}"))?;
    ensure!(reader.is_empty(), "extra data after block {height}");
    ensure!(
        block.coinbase_height() == Some(Height(height)),
        "coinbase height mismatch at {height}"
    );
    Ok(block)
}

fn inspect(reader: impl Read) -> Result<()> {
    let mut reader = BufReader::new(reader);
    while let Some(Frame {
        height,
        bytes: raw,
        omitted,
    }) = next_frame(&mut reader)?
    {
        let block = decode(height, &raw)?;
        let mut commitment = Sha256::new();
        let mut retained = 0;
        for tx in &block.transactions {
            if tx.is_coinbase() || !tx.inputs().is_empty() || !tx.outputs().is_empty() {
                let mut bytes = Vec::new();
                tx.zcash_serialize(&mut bytes)?;
                commitment.update(u64::try_from(bytes.len())?.to_le_bytes());
                commitment.update(bytes);
                retained += 1;
            }
        }
        let (size, total) = omitted.unwrap_or((raw.len() as u32, block.transactions.len() as u32));
        println!(
            "{height}\t{}\t{}\t{total}\t{size}\t{retained}\t{}",
            block.hash(),
            block.header.time.timestamp(),
            hex::encode(commitment.finalize())
        );
    }
    Ok(())
}

fn scan(path: &Path, reader: impl Read) -> Result<()> {
    let mut db = open_db(path)?;
    let checkpoint: Option<(u32, Vec<u8>)> = db
        .query_row(
            "SELECT height, hash FROM blocks ORDER BY height DESC LIMIT 1",
            [],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )
        .optional()?;
    let mut expected = checkpoint.as_ref().map_or(0, |(height, _)| height + 1);
    let mut prefix = checkpoint.map_or(vec![0; 32], |(_, hash)| hash);
    let mut reader = BufReader::new(reader);
    let network = Network::Mainnet;
    let mut db_batch = db.transaction()?;
    let mut last = None;
    while let Some(Frame {
        height,
        bytes: raw,
        omitted,
    }) = next_frame(&mut reader)?
    {
        ensure!(
            height == expected,
            "missing or out-of-order height: got {height}, expected {expected}"
        );
        let block = decode(height, &raw)?;
        ensure!(
            block.header.previous_block_hash.0 == prefix.as_slice(),
            "canonical chain does not extend saved hash at {height}"
        );
        prefix = block.hash().0.into();
        let upgrade = NetworkUpgrade::current(&network, Height(height));
        let mut counts = [0_i64; 4];
        for tx in &block.transactions {
            let tx_hash = tx.hash().0;
            if tx.is_coinbase() {
                let [Input::Coinbase { data, .. }] = tx.inputs() else {
                    bail!("invalid coinbase shape at {height}");
                };
                db_batch
                    .prepare_cached("INSERT INTO coinbases VALUES (?1,?2,?3)")?
                    .execute(params![height, tx_hash.as_slice(), data])?;
            } else if !tx.inputs().is_empty() {
                counts[0] += tx.inputs().len() as i64;
                let spent = resolve(&db_batch, tx.inputs()).with_context(|| {
                    format!("resolve inputs at {height}, transaction {}", tx.hash())
                })?;
                counts[1] += spent.len() as i64;
                let previous = Arc::new(spent.iter().map(|spend| spend.0.clone()).collect());
                match replay::transaction(tx, upgrade, previous) {
                    Ok(replayed) => {
                        for (index, (result, (out, cb, output_index))) in
                            replayed.into_iter().zip(spent).enumerate()
                        {
                            match result {
                                Ok(signatures) => {
                                    counts[2] += 1;
                                    counts[3] += i64::from(signatures.is_empty());
                                    save_signatures(
                                        &db_batch,
                                        &network,
                                        height,
                                        &tx_hash,
                                        index,
                                        &out,
                                        cb,
                                        output_index,
                                        signatures,
                                    )?;
                                }
                                Err(error) => save_failure(
                                    &db_batch,
                                    height,
                                    &tx_hash,
                                    Some(index),
                                    tx.version(),
                                    &error,
                                )?,
                            }
                        }
                    }
                    Err(error) => {
                        save_failure(&db_batch, height, &tx_hash, None, tx.version(), &error)?
                    }
                }
            }
            let mut insert =
                db_batch.prepare_cached("INSERT INTO outputs VALUES (?1,?2,?3,?4,?5)")?;
            for (index, output) in tx.outputs().iter().enumerate() {
                // OP_RETURN scripts cannot be spent, so they need no space in the output index.
                if output.lock_script.as_raw_bytes().first() == Some(&0x6a) {
                    continue;
                }
                insert.execute(params![
                    tx_hash.as_slice(),
                    index as u32,
                    i64::from(output.value),
                    output.lock_script.as_raw_bytes(),
                    tx.is_coinbase().then_some(height)
                ])?;
            }
        }
        let retained = block.transactions.len() as u32;
        let (original_bytes, original_transactions) =
            omitted.unwrap_or((raw.len() as u32, retained));
        if omitted.is_some() {
            ensure!(
                original_transactions > retained,
                "no transactions omitted at {height}"
            );
            db_batch
                .prepare_cached("INSERT INTO compact_blocks VALUES (?1,?2,?3)")?
                .execute(params![height, raw.len() as u32 + 8, retained])?;
        }
        db_batch
            .prepare_cached("INSERT INTO blocks VALUES (?1,?2,?3,?4,?5,?6,?7,?8,?9)")?
            .execute(params![
                height,
                prefix,
                block.header.time.timestamp(),
                original_bytes,
                original_transactions,
                counts[0],
                counts[1],
                counts[2],
                counts[3]
            ])?;
        expected += 1;
        last = Some(height);
        if expected % 512 == 0 {
            db_batch.commit()?;
            eprintln!("committed height={height} hash={}", block.hash());
            db_batch = db.transaction()?;
        }
    }
    db_batch.commit()?;
    if let Some(height) = last {
        eprintln!("finished input at height={height}");
    }
    Ok(())
}

fn resolve(batch: &Transaction<'_>, inputs: &[Input]) -> Result<Vec<(Output, Option<u32>, u32)>> {
    let mut remove = batch.prepare_cached(
        "DELETE FROM outputs WHERE tx=?1 AND out=?2 RETURNING value,script,coinbase",
    )?;
    inputs
        .iter()
        .map(|input| {
            let Input::PrevOut { outpoint, .. } = input else {
                bail!("unexpected coinbase input");
            };
            let (value, script, coinbase): (i64, Vec<u8>, Option<u32>) = remove
                .query_row(params![outpoint.hash.0.as_slice(), outpoint.index], |r| {
                    Ok((r.get(0)?, r.get(1)?, r.get(2)?))
                })
                .with_context(|| format!("missing previous output {outpoint:?}"))?;
            Ok((
                Output::new(value.try_into()?, Script::new(&script)),
                coinbase,
                outpoint.index,
            ))
        })
        .collect()
}

fn save_signatures(
    batch: &Transaction<'_>,
    network: &Network,
    height: u32,
    tx: &[u8; 32],
    index: usize,
    previous: &Output,
    coinbase: Option<u32>,
    output_index: u32,
    mut signatures: Vec<replay::Signature>,
) -> Result<()> {
    let address = previous.address(network).map(|address| address.to_string());
    let owner = address
        .as_deref()
        .filter(|address| address.starts_with("t1"));
    signatures.sort_unstable_by_key(|signature| (signature.key, signature.id));
    signatures.dedup_by_key(|signature| (signature.key, signature.id));
    let mut insert =
        batch.prepare_cached("INSERT INTO signatures VALUES (?1,?2,?3,?4,?5,?6,?7,?8,?9,?10)")?;
    for signature in signatures {
        insert.execute(params![
            height,
            tx.as_slice(),
            index as u32,
            signature.key.as_slice(),
            signature.id.as_slice(),
            owner,
            coinbase,
            coinbase.map(|_| output_index),
            coinbase.map(|_| i64::from(previous.value)),
            address
        ])?;
    }
    Ok(())
}

fn save_failure(
    batch: &Transaction<'_>,
    height: u32,
    tx: &[u8; 32],
    index: Option<usize>,
    version: u32,
    error: &anyhow::Error,
) -> Result<()> {
    batch
        .prepare_cached("INSERT INTO failures VALUES (?1,?2,?3,?4,?5)")?
        .execute(params![
            height,
            tx.as_slice(),
            index.map(|index| index as u32),
            version,
            format!("{error:#}")
        ])?;
    Ok(())
}

fn protocol_recipients(cutoff: u32) -> Result<()> {
    let network = Network::Mainnet;
    let mut recipients: std::collections::BTreeSet<_> = network
        .founder_address_list()
        .iter()
        .map(ToString::to_string)
        .collect();
    let mut height = 0;
    while height <= cutoff {
        if let Some(funding) = network.funding_streams(Height(height)) {
            for recipient in funding.recipients().values() {
                recipients.extend(recipient.addresses().iter().map(ToString::to_string));
            }
            height = funding.height_range().end.0;
        } else {
            height += 1;
        }
    }
    if let Some(height) = NetworkUpgrade::Nu6_1.activation_height(&network) {
        if height.0 <= cutoff {
            recipients.extend(
                network
                    .lockbox_disbursements(height)
                    .into_iter()
                    .map(|(address, _)| address.to_string()),
            );
        }
    }
    for address in recipients {
        println!("{address}");
    }
    Ok(())
}

fn verify_sample(reader: impl Read) -> Result<()> {
    use std::collections::HashMap;
    use zakura_chain::transaction::{Hash, Transaction};

    let mut reader = BufReader::new(reader);
    let Frame {
        height, bytes: raw, ..
    } = next_frame(&mut reader)?.context("missing sample block")?;
    let block = decode(height, &raw)?;
    let mut previous: HashMap<Hash, _> = block
        .transactions
        .iter()
        .map(|tx| (tx.hash(), tx.clone()))
        .collect();
    while let Some(Frame { bytes: raw, .. }) = next_frame(&mut reader)? {
        let tx = Arc::new(Transaction::zcash_deserialize(&raw[..])?);
        previous.insert(tx.hash(), tx);
    }
    let upgrade = NetworkUpgrade::current(&Network::Mainnet, Height(height));
    for tx in &block.transactions {
        if tx.is_coinbase() || tx.inputs().is_empty() {
            continue;
        }
        let outputs = tx
            .inputs()
            .iter()
            .map(|input| {
                let Input::PrevOut { outpoint, .. } = input else {
                    bail!("unexpected coinbase input");
                };
                previous
                    .get(&outpoint.hash)
                    .and_then(|tx| tx.outputs().get(outpoint.index as usize))
                    .cloned()
                    .with_context(|| format!("missing sample previous output {outpoint:?}"))
            })
            .collect::<Result<Vec<_>>>()?;
        let results = replay::transaction(tx, upgrade, Arc::new(outputs))?;
        let mut signatures = 0;
        for result in results {
            signatures += result?.len();
        }
        println!(
            "height={height} tx={} version={} inputs={} signatures={signatures}",
            tx.hash(),
            tx.version(),
            tx.inputs().len()
        );
    }
    Ok(())
}
