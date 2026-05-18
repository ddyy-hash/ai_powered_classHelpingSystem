#!/usr/bin/env python3
"""
split_graphs.py - Split merged knowledge graph into per-book subgraphs + cross-book edges.

Takes a merged LearningChunkGraph and produces:
1. One subgraph per book (identified by slug)
2. One cross-book graph containing only edges that connect nodes from different books

Usage:
    python -m src.split_graphs
    python -m src.split_graphs --input data/out/LearningChunkGraph_longrange.json
    python -m src.split_graphs --output-dir data/out/split/
"""

from dotenv import load_dotenv

load_dotenv()

import argparse
import json
import logging
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

# Add project root to PYTHONPATH
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils.exit_codes import (
    EXIT_INPUT_ERROR,
    EXIT_RUNTIME_ERROR,
    EXIT_SUCCESS,
)
from src.utils.validation import validate_json

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)-8s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def extract_source_slug(node_id: str) -> str:
    """
    Extract source file slug from node ID.

    Node ID formats:
    - Chunk: {slug}:c:{position}
    - Assessment: {slug}:q:{position}:{index}
    - Concept: {slug}:p:{concept_name}

    Returns:
        Source slug (e.g., 'java101', 'cs_intro')
    """
    parts = node_id.split(":")
    if len(parts) >= 2:
        return parts[0]
    return "unknown"


def load_graph(input_path: Path) -> Dict[str, Any]:
    """Load and validate graph."""
    if not input_path.exists():
        raise FileNotFoundError(f"Graph file not found: {input_path}")

    with open(input_path, encoding="utf-8") as f:
        graph_data = json.load(f)

    if "nodes" not in graph_data or "edges" not in graph_data:
        raise ValueError("Invalid graph structure: missing nodes or edges")

    validate_json(
        {"nodes": graph_data["nodes"], "edges": graph_data["edges"]}, "LearningChunkGraph"
    )

    logger.info(f"Loaded graph: {len(graph_data['nodes'])} nodes, {len(graph_data['edges'])} edges")
    return graph_data


def split_graph_by_slug(graph: Dict[str, Any]) -> Tuple[Dict[str, Dict], Dict]:
    """
    Split merged graph into per-book subgraphs + cross-book graph.

    Args:
        graph: Merged LearningChunkGraph

    Returns:
        Tuple of (
            {slug: subgraph_dict},
            cross_book_graph_dict
        )
    """
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])
    meta = graph.get("_meta", {})

    # Group nodes by slug
    slug_nodes: Dict[str, List[Dict]] = defaultdict(list)
    for node in nodes:
        slug = extract_source_slug(node["id"])
        slug_nodes[slug].append(node)

    # Classify edges: same-book vs cross-book
    same_book_edges: Dict[str, List[Dict]] = defaultdict(list)
    cross_book_edges: List[Dict] = []

    for edge in edges:
        source_slug = extract_source_slug(edge["source"])
        target_slug = extract_source_slug(edge["target"])

        if source_slug == target_slug:
            # Same book edge
            same_book_edges[source_slug].append(edge)
        else:
            # Cross-book edge
            cross_book_edges.append(edge)

    logger.info(f"Found {len(slug_nodes)} books: {list(slug_nodes.keys())}")
    logger.info(f"Cross-book edges: {len(cross_book_edges)}")

    # Build per-book subgraphs
    slug_subgraphs: Dict[str, Dict] = {}
    for slug, slug_node_list in slug_nodes.items():
        book_edges = same_book_edges.get(slug, [])

        subgraph = {
            "nodes": slug_node_list,
            "edges": book_edges,
            "_meta": {
                **meta,
                "title": f"{meta.get('title', 'Graph')} - {slug}",
                "slug": slug,
                "split_type": "per_book",
            },
        }

        # Validate
        validate_json(
            {"nodes": subgraph["nodes"], "edges": subgraph["edges"]}, "LearningChunkGraph"
        )

        slug_subgraphs[slug] = subgraph
        logger.info(f"Book '{slug}': {len(slug_node_list)} nodes, {len(book_edges)} edges")

    # Build cross-book graph (only nodes involved in cross-book edges + the edges)
    cross_book_node_ids: Set[str] = set()
    for edge in cross_book_edges:
        cross_book_node_ids.add(edge["source"])
        cross_book_node_ids.add(edge["target"])

    # Get full node data for cross-book nodes
    cross_book_nodes = [n for n in nodes if n["id"] in cross_book_node_ids]

    cross_book_graph = {
        "nodes": cross_book_nodes,
        "edges": cross_book_edges,
        "_meta": {
            **meta,
            "title": f"{meta.get('title', 'Graph')} - Cross-Book Migration",
            "split_type": "cross_book",
            "source_books": list(slug_nodes.keys()),
        },
    }

    if cross_book_nodes:
        validate_json(
            {"nodes": cross_book_graph["nodes"], "edges": cross_book_graph["edges"]},
            "LearningChunkGraph",
        )

    logger.info(f"Cross-book graph: {len(cross_book_nodes)} nodes, {len(cross_book_edges)} edges")

    return slug_subgraphs, cross_book_graph


def save_subgraphs(
    slug_subgraphs: Dict[str, Dict],
    cross_book_graph: Dict,
    output_dir: Path,
) -> List[Path]:
    """
    Save all subgraphs to files.

    Args:
        slug_subgraphs: {slug: subgraph_dict}
        cross_book_graph: cross-book graph dict
        output_dir: Directory to save files

    Returns:
        List of output file paths
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    output_files = []

    # Save per-book graphs
    for slug, subgraph in slug_subgraphs.items():
        output_file = output_dir / f"LearningChunkGraph_{slug}.json"
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(subgraph, f, ensure_ascii=False, indent=2)
        output_files.append(output_file)
        logger.info(f"Saved: {output_file}")

    # Save cross-book graph
    cross_book_file = output_dir / "LearningChunkGraph_cross_book.json"
    with open(cross_book_file, "w", encoding="utf-8") as f:
        json.dump(cross_book_graph, f, ensure_ascii=False, indent=2)
    output_files.append(cross_book_file)
    logger.info(f"Saved: {cross_book_file}")

    return output_files


def main(argv=None):
    """Main function for splitting graphs."""

    parser = argparse.ArgumentParser(
        description="Split merged knowledge graph into per-book subgraphs + cross-book graph",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Split default file
  python -m src.split_graphs

  # Split custom file
  python -m src.split_graphs --input data/out/LearningChunkGraph_longrange.json

  # Custom output directory
  python -m src.split_graphs --output-dir data/out/split/
        """,
    )

    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/out/LearningChunkGraph_longrange.json"),
        help="Input merged graph file",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/out/split"),
        help="Output directory for subgraphs",
    )

    args = parser.parse_args(argv)

    try:
        logger.info("Starting split_graphs.py")

        # Load graph
        try:
            graph = load_graph(args.input)
        except FileNotFoundError as e:
            logger.error(f"Input file not found: {e}")
            return EXIT_INPUT_ERROR
        except ValueError as e:
            logger.error(f"Invalid graph: {e}")
            return EXIT_INPUT_ERROR

        # Split
        slug_subgraphs, cross_book_graph = split_graph_by_slug(graph)

        if not slug_subgraphs:
            logger.warning("No books found in graph")
            return EXIT_INPUT_ERROR

        # Save
        output_files = save_subgraphs(slug_subgraphs, cross_book_graph, args.output_dir)

        logger.info(f"Split complete: {len(output_files)} files written")
        print(f"\n✓ Split complete: {len(output_files)} files written to {args.output_dir}")
        for f in output_files:
            print(f"  - {f.name}")

        return EXIT_SUCCESS

    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        return EXIT_RUNTIME_ERROR


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
