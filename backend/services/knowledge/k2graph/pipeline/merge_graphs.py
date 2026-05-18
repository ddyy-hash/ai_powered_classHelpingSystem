#!/usr/bin/env python3
"""
merge_graphs.py - Utility for merging knowledge graphs from multiple books.

Merges multiple LearningChunkGraph files into a single unified graph,
preserving node IDs, edges, and metadata from all sources.

Usage:
    python -m src.merge_graphs

Input files:
    data/out/LearningChunkGraph_book1.json
    data/out/LearningChunkGraph_book2.json
    (or specify custom files via --input flag)

Output:
    data/out/LearningChunkGraph_merged.json
"""

from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List

# Add project root to PYTHONPATH for correct imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils.console_encoding import setup_console_encoding
from src.utils.exit_codes import (
    EXIT_INPUT_ERROR,
    EXIT_RUNTIME_ERROR,
    EXIT_SUCCESS,
)
from src.utils.validation import validate_json

setup_console_encoding()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)-8s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def load_graph(file_path: Path) -> Dict[str, Any]:
    """
    Load a knowledge graph from JSON file.

    Args:
        file_path: Path to graph file

    Returns:
        Graph dictionary with nodes, edges, and optional _meta

    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If graph structure is invalid
    """
    if not file_path.exists():
        raise FileNotFoundError(f"Graph file not found: {file_path}")

    with open(file_path, encoding="utf-8") as f:
        graph_data = json.load(f)

    # Validate basic structure
    if "nodes" not in graph_data or "edges" not in graph_data:
        raise ValueError(f"Invalid graph structure in {file_path}: missing nodes or edges")

    return graph_data


def merge_graphs(graph_files: List[Path]) -> Dict[str, Any]:
    """
    Merge multiple knowledge graphs into one.

    Merging strategy:
    - All nodes are included (no deduplication at this stage)
    - All edges are included
    - Metadata is combined with source information
    - Node ID conflicts are detected but not resolved (dedup.py handles this)

    Args:
        graph_files: List of paths to graph files to merge

    Returns:
        Merged graph dictionary

    Raises:
        ValueError: If any graph is invalid
    """
    if not graph_files:
        raise ValueError("No graph files provided")

    merged_nodes: List[Dict] = []
    merged_edges: List[Dict] = []
    merged_metadata: Dict[str, Any] = {"merge_sources": []}

    # Track node IDs for conflict detection
    node_id_sources: Dict[str, List[str]] = {}

    for graph_file in graph_files:
        logger.info(f"Loading graph from {graph_file.name}")
        graph = load_graph(graph_file)

        # Track source
        source_name = graph_file.stem
        merged_metadata["merge_sources"].append(
            {
                "file": graph_file.name,
                "nodes_count": len(graph["nodes"]),
                "edges_count": len(graph["edges"]),
            }
        )

        # Merge nodes
        for node in graph["nodes"]:
            node_id = node["id"]
            if node_id not in node_id_sources:
                node_id_sources[node_id] = []
            node_id_sources[node_id].append(source_name)
            merged_nodes.append(node)

        # Merge edges
        for edge in graph["edges"]:
            merged_edges.append(edge)

        # Merge metadata if present
        if "_meta" in graph:
            merged_metadata[f"meta_{source_name}"] = graph["_meta"]

    # Detect and report conflicts
    conflicts = {nid: sources for nid, sources in node_id_sources.items() if len(sources) > 1}
    if conflicts:
        logger.warning(f"Detected {len(conflicts)} node ID conflicts:")
        for node_id, sources in list(conflicts.items())[:5]:  # Show first 5
            logger.warning(f"  {node_id}: present in {', '.join(sources)}")
        logger.warning("Conflicts will be resolved by dedup.py in the next pipeline stage")

    logger.info(
        f"Merged graph: {len(merged_nodes)} nodes, {len(merged_edges)} edges "
        f"from {len(graph_files)} sources"
    )

    # Validate merged graph
    try:
        validate_json({"nodes": merged_nodes, "edges": merged_edges}, "LearningChunkGraph")
        logger.info("Merged graph validation passed")
    except Exception as e:
        logger.error(f"Merged graph validation failed: {e}")
        raise

    return {"nodes": merged_nodes, "edges": merged_edges, "_meta": merged_metadata}


def find_input_files(input_dir: Path, pattern: str = "LearningChunkGraph_*.json") -> List[Path]:
    """
    Find graph files in a directory matching the pattern.

    Args:
        input_dir: Directory to search
        pattern: Glob pattern (default: LearningChunkGraph_*.json)

    Returns:
        Sorted list of matching files
    """
    files = sorted(input_dir.glob(pattern))

    # Exclude already merged/processed files
    exclude_patterns = ["merged", "longrange", "wow", "failed"]
    filtered = []
    for f in files:
        if not any(p in f.stem for p in exclude_patterns):
            filtered.append(f)

    return filtered


def main(argv=None):
    """Main function for merging knowledge graphs."""

    # CLI setup
    parser = argparse.ArgumentParser(
        description="Merge multiple knowledge graphs into a unified graph",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Merge all graphs in data/out/
  python -m src.merge_graphs

  # Merge specific files
  python -m src.merge_graphs --input graph1.json graph2.json

  # Custom output
  python -m src.merge_graphs --output custom_merged.json
        """,
    )

    parser.add_argument(
        "--input",
        nargs="+",
        type=Path,
        help="Specific graph files to merge (default: all LearningChunkGraph_*.json in data/out/)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/out/LearningChunkGraph_merged.json"),
        help="Output file path (default: data/out/LearningChunkGraph_merged.json)",
    )

    args = parser.parse_args(argv)

    try:
        logger.info("Starting merge_graphs.py")

        # Determine input files
        if args.input:
            input_files = args.input
            # Validate all files exist
            for f in input_files:
                if not f.exists():
                    logger.error(f"Input file not found: {f}")
                    return EXIT_INPUT_ERROR
        else:
            input_dir = Path("data/out")
            if not input_dir.exists():
                logger.error(f"Input directory not found: {input_dir}")
                return EXIT_INPUT_ERROR

            input_files = find_input_files(input_dir)
            if not input_files:
                logger.warning(f"No graph files found in {input_dir}")
                return EXIT_SUCCESS

        if len(input_files) < 2:
            logger.warning(
                f"Only {len(input_files)} graph file(s) found. "
                "Merging requires at least 2 graphs. "
                "Run itext2kg_graph.py for each book first."
            )
            return EXIT_INPUT_ERROR

        logger.info(f"Merging {len(input_files)} graphs: {[f.name for f in input_files]}")

        # Merge graphs
        merged_graph = merge_graphs(input_files)

        # Create output directory
        args.output.parent.mkdir(parents=True, exist_ok=True)

        # Save merged graph
        logger.info(f"Saving merged graph to {args.output}")
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(merged_graph, f, ensure_ascii=False, indent=2)

        logger.info(
            f"Merge completed: {len(merged_graph['nodes'])} nodes, "
            f"{len(merged_graph['edges'])} edges"
        )

        return EXIT_SUCCESS

    except FileNotFoundError as e:
        logger.error(f"File not found: {e}")
        return EXIT_INPUT_ERROR
    except ValueError as e:
        logger.error(f"Validation error: {e}")
        return EXIT_INPUT_ERROR
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        return EXIT_RUNTIME_ERROR


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
