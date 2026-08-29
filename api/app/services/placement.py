"""Pure rendezvous (highest-random-weight) hashing for chunk-to-node placement.

No I/O and no model imports here on purpose: this is the one piece of the
replication design that's cheap to unit test in isolation.
"""

import hashlib


def _rendezvous_score(chunk_hash: str, node_id: str) -> int:
    digest = hashlib.sha256(f"{chunk_hash}:{node_id}".encode()).digest()
    return int.from_bytes(digest, "big")


def rank_nodes_for_chunk(chunk_hash, node_ids):
    """Deterministic ranking of candidate nodes for a chunk, highest-scoring first."""
    return sorted(node_ids, key=lambda node_id: _rendezvous_score(chunk_hash, node_id), reverse=True)
