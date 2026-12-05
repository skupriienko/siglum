#![forbid(unsafe_code)]

use std::collections::{BTreeMap, BTreeSet};

/// Compute deterministic PageRank scores over a directed adjacency map.
pub fn compute_pagerank(
    nodes: &[String],
    out_edges: &BTreeMap<String, Vec<String>>,
    damping: f64,
    max_iter: usize,
    tolerance: f64,
) -> BTreeMap<String, f64> {
    let n = nodes.len();
    let mut scores = BTreeMap::new();
    if n == 0 {
        return scores;
    }
    let init = 1.0 / (n as f64);
    for node in nodes {
        scores.insert(node.clone(), init);
    }

    let mut in_edges: BTreeMap<String, Vec<String>> = BTreeMap::new();
    for node in nodes {
        in_edges.insert(node.clone(), Vec::new());
    }
    for (src, targets) in out_edges {
        for tgt in targets {
            if let Some(list) = in_edges.get_mut(tgt) {
                list.push(src.clone());
            }
        }
    }

    for _ in 0..max_iter {
        let mut next_scores = BTreeMap::new();
        let mut diff = 0.0;
        let base = (1.0 - damping) / (n as f64);
        for node in nodes {
            let mut sum = 0.0;
            if let Some(srcs) = in_edges.get(node) {
                for src in srcs {
                    let out_deg = out_edges.get(src).map_or(0, Vec::len);
                    if out_deg > 0 {
                        sum += scores.get(src).copied().unwrap_or(0.0) / (out_deg as f64);
                    }
                }
            }
            let val = base + damping * sum;
            diff += (val - scores.get(node).copied().unwrap_or(0.0)).abs();
            next_scores.insert(node.clone(), val);
        }
        scores = next_scores;
        if diff < tolerance {
            break;
        }
    }
    scores
}

/// Follow `superseded_by` edges with cycle detection.
pub fn follow_supersession(
    start: &str,
    supersession_map: &BTreeMap<String, String>,
) -> (Vec<String>, bool) {
    let mut chain = vec![start.to_string()];
    let mut seen = BTreeSet::new();
    seen.insert(start.to_string());
    let mut cur = start;
    while let Some(next) = supersession_map.get(cur) {
        if !seen.insert(next.clone()) {
            return (chain, true);
        }
        chain.push(next.clone());
        cur = next.as_str();
    }
    (chain, false)
}
