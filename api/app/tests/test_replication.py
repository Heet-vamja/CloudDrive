from app.services.placement import rank_nodes_for_chunk


def test_rank_is_deterministic():
    nodes = ["storage-node-1", "storage-node-2", "storage-node-3"]
    ranked_a = rank_nodes_for_chunk("abc123", nodes)
    ranked_b = rank_nodes_for_chunk("abc123", nodes)
    assert ranked_a == ranked_b
    assert set(ranked_a) == set(nodes)


def test_rank_differs_across_chunks():
    nodes = ["storage-node-1", "storage-node-2", "storage-node-3"]
    rankings = {tuple(rank_nodes_for_chunk(f"chunk-{i}", nodes)) for i in range(20)}
    # with 3 nodes there are only 6 possible orderings, but 20 varied inputs should
    # produce more than a single fixed ranking (i.e. placement isn't node-order-biased)
    assert len(rankings) > 1


def test_rank_survives_node_removal():
    """Removing an unhealthy node should not reshuffle the relative order of the rest
    (the rendezvous-hashing property that limits reshuffling on membership changes)."""
    all_nodes = ["storage-node-1", "storage-node-2", "storage-node-3"]
    reduced_nodes = ["storage-node-1", "storage-node-3"]

    full_ranking = [n for n in rank_nodes_for_chunk("abc123", all_nodes) if n in reduced_nodes]
    reduced_ranking = rank_nodes_for_chunk("abc123", reduced_nodes)

    assert full_ranking == reduced_ranking
