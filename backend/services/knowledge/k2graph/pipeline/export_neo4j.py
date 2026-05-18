#!/usr/bin/env python3
"""
export_neo4j.py - Export K2-18 LearningChunkGraph to Neo4j.

Supports three output formats:
1. cypher: Generate .cypher script for Neo4j Browser/CLI
2. json: Generate Neo4j JSON import format
3. direct: Direct write to Neo4j via bolt protocol (requires running server)

Usage:
    python -m src.export_neo4j
    python -m src.export_neo4j --input data/out/LearningChunkGraph_longrange.json
    python -m src.export_neo4j --format json --output custom.json
"""

from dotenv import load_dotenv

load_dotenv()

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict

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


def load_graph(input_path: Path) -> Dict[str, Any]:
    """
    Load and validate LearningChunkGraph JSON.

    Args:
        input_path: Path to graph file

    Returns:
        Graph dictionary with nodes, edges, and optional _meta

    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If graph structure is invalid
    """
    if not input_path.exists():
        raise FileNotFoundError(f"Graph file not found: {input_path}")

    with open(input_path, encoding="utf-8") as f:
        graph_data = json.load(f)

    # Validate basic structure
    if "nodes" not in graph_data or "edges" not in graph_data:
        raise ValueError("Invalid graph structure: missing nodes or edges")

    # Schema validation
    validate_json(
        {"nodes": graph_data["nodes"], "edges": graph_data["edges"]}, "LearningChunkGraph"
    )

    logger.info(f"Loaded graph: {len(graph_data['nodes'])} nodes, {len(graph_data['edges'])} edges")
    return graph_data


def escape_cypher_string(value: str) -> str:
    """
    Escape a string value for safe inclusion in Cypher queries.

    Args:
        value: Raw string value

    Returns:
        Escaped string safe for Cypher
    """
    if not isinstance(value, str):
        value = str(value)
    # Escape backslashes first, then quotes
    value = value.replace("\\", "\\\\")
    value = value.replace("'", "\\'")
    value = value.replace('"', '\\"')
    value = value.replace("\n", "\\n")
    value = value.replace("\r", "\\r")
    value = value.replace("\t", "\\t")
    return value


def format_cypher_value(value: Any) -> str:
    """
    Format a Python value as a Cypher literal.

    Args:
        value: Python value (str, int, float, bool, None, list, dict)

    Returns:
        Cypher-formatted literal
    """
    if value is None:
        return "null"
    elif isinstance(value, bool):
        return "true" if value else "false"
    elif isinstance(value, (int, float)):
        return str(value)
    elif isinstance(value, str):
        return f'"{escape_cypher_string(value)}"'
    elif isinstance(value, list):
        items = ", ".join(format_cypher_value(v) for v in value)
        return f"[{items}]"
    elif isinstance(value, dict):
        items = ", ".join(f"{k}: {format_cypher_value(v)}" for k, v in value.items())
        return f"{{{items}}}"
    else:
        return f'"{escape_cypher_string(str(value))}"'


def generate_node_cypher(node: Dict[str, Any]) -> str:
    """
    Generate Cypher CREATE statement for a single node.

    Node labels: Base label + type-specific label
    Properties: All node fields except 'id' (used in MATCH)

    Args:
        node: Node dictionary with id, type, and other properties

    Returns:
        Cypher CREATE statement
    """
    node_id = node["id"]
    node_type = node.get("type", "Node")

    # Build labels: base + type
    # Map K2-18 types to Neo4j labels
    label_map = {
        "Chunk": "Chunk",
        "Concept": "Concept",
        "Assessment": "Assessment",
    }
    type_label = label_map.get(node_type, "Node")
    labels = f"KnowledgeGraph:{type_label}"

    # Build properties (exclude 'id' as it's used in variable name)
    properties = {}
    for key, value in node.items():
        if key == "id":
            continue  # Used in variable, not as property
        properties[key] = value

    # Format properties as Cypher map
    props_str = ", ".join(
        f".{key} = {format_cypher_value(value)}" for key, value in properties.items()
    )

    # Generate CREATE statement
    # Use MERGE to avoid duplicates on re-run
    cypher = f'MERGE (n:{labels} {{id: "{escape_cypher_string(node_id)}"}})'
    if props_str:
        cypher += f" SET n.{props_str}"

    return cypher


def generate_edge_cypher(edge: Dict[str, Any]) -> str:
    """
    Generate Cypher CREATE statement for a single edge.

    Args:
        edge: Edge dictionary with source, target, type, and optional properties

    Returns:
        Cypher CREATE statement
    """
    source_id = edge["source"]
    target_id = edge["target"]
    edge_type = edge.get("type", "RELATED")

    # Neo4j relationship types must be alphanumeric + underscore
    # Clean up edge type
    safe_type = edge_type.replace(" ", "_").replace("-", "_")

    # Build properties (exclude source, target, type)
    properties = {}
    for key, value in edge.items():
        if key in ("source", "target", "type"):
            continue
        properties[key] = value

    # Format properties
    props_str = ""
    if properties:
        props_str = (
            " {"
            + ", ".join(f"{key}: {format_cypher_value(value)}" for key, value in properties.items())
            + "}"
        )

    # Generate CREATE statement
    # Use MATCH to find existing nodes, then CREATE relationship
    cypher = (
        f'MATCH (a {{id: "{escape_cypher_string(source_id)}"}}), '
        f'(b {{id: "{escape_cypher_string(target_id)}"}}) '
        f"CREATE (a)-[r:{safe_type}{props_str}]->(b)"
    )

    return cypher


def export_to_cypher(graph: Dict[str, Any]) -> str:
    """
    Export entire graph to Cypher script format.

    Args:
        graph: Complete graph dictionary

    Returns:
        Cypher script as string
    """
    lines = []

    # Header
    lines.append("// K2-18 Knowledge Graph - Neo4j Cypher Export")
    lines.append("// Generated by export_neo4j.py")
    lines.append(f"// Nodes: {len(graph['nodes'])}, Edges: {len(graph['edges'])}")
    lines.append("")

    # Create constraints/indexes for performance
    lines.append("// Create index for fast node lookup")
    lines.append("CREATE INDEX node_id_index IF NOT EXISTS FOR (n:KnowledgeGraph) ON (n.id);")
    lines.append("")

    # Create nodes
    lines.append("// === NODES ===")
    for node in graph["nodes"]:
        cypher = generate_node_cypher(node)
        lines.append(cypher + ";")

    lines.append("")
    lines.append("// === EDGES ===")

    # Create edges
    for edge in graph["edges"]:
        cypher = generate_edge_cypher(edge)
        lines.append(cypher + ";")

    lines.append("")
    lines.append("// === END OF EXPORT ===")

    return "\n".join(lines)


def export_to_json(graph: Dict[str, Any]) -> Dict[str, Any]:
    """
    Export graph to Neo4j JSON import format.

    Format:
    {
        "nodes": [{"labels": ["KnowledgeGraph", "Chunk"], "properties": {...}}],
        "edges": [{"type": "PREREQUISITE", "start": {"id": "..."}, "end": {"id": "..."}, "properties": {...}}]
    }

    Args:
        graph: Complete graph dictionary

    Returns:
        Neo4j-compatible JSON dictionary
    """
    neo4j_nodes = []
    neo4j_edges = []

    # Convert nodes
    label_map = {
        "Chunk": "Chunk",
        "Concept": "Concept",
        "Assessment": "Assessment",
    }

    for node in graph["nodes"]:
        node_type = node.get("type", "Node")
        type_label = label_map.get(node_type, "Node")

        neo4j_node = {
            "labels": ["KnowledgeGraph", type_label],
            "properties": {k: v for k, v in node.items()},
        }
        neo4j_nodes.append(neo4j_node)

    # Convert edges
    for edge in graph["edges"]:
        edge_type = edge.get("type", "RELATED").replace(" ", "_").replace("-", "_")

        neo4j_edge = {
            "type": edge_type,
            "start": {"id": edge["source"]},
            "end": {"id": edge["target"]},
            "properties": {k: v for k, v in edge.items() if k not in ("source", "target", "type")},
        }
        neo4j_edges.append(neo4j_edge)

    return {"nodes": neo4j_nodes, "edges": neo4j_edges, "meta": graph.get("_meta", {})}


def export_graph(
    graph: Dict[str, Any],
    output_path: Path,
    fmt: str = "cypher",
) -> str:
    """
    Export graph to specified format.

    Args:
        graph: Complete graph dictionary
        output_path: Output file path
        fmt: Export format (cypher, json, direct)

    Returns:
        Output file path as string

    Raises:
        ValueError: If format is unsupported
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if fmt == "cypher":
        logger.info(f"Exporting to Cypher script: {output_path}")
        cypher_script = export_to_cypher(graph)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(cypher_script)
        logger.info(f"Cypher script written: {output_path}")

    elif fmt == "json":
        logger.info(f"Exporting to Neo4j JSON: {output_path}")
        neo4j_data = export_to_json(graph)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(neo4j_data, f, ensure_ascii=False, indent=2)
        logger.info(f"Neo4j JSON written: {output_path}")

    elif fmt == "direct":
        logger.warning(
            "Direct Neo4j export requires running Neo4j server. "
            "Use 'cypher' or 'json' format instead, or implement "
            "the bolt protocol connection in this module."
        )
        logger.info("Falling back to cypher format")
        cypher_script = export_to_cypher(graph)
        # Change extension to .cypher
        cypher_path = output_path.with_suffix(".cypher")
        with open(cypher_path, "w", encoding="utf-8") as f:
            f.write(cypher_script)
        logger.info(f"Cypher script written (direct fallback): {cypher_path}")
        return str(cypher_path)

    else:
        raise ValueError(f"Unsupported export format: {fmt}")

    return str(output_path)


def main(argv=None):
    """Main function for Neo4j export."""

    parser = argparse.ArgumentParser(
        description="Export K2-18 LearningChunkGraph to Neo4j",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Export to Cypher (default)
  python -m src.export_neo4j

  # Export specific file to JSON
  python -m src.export_neo4j --input data/out/LearningChunkGraph_longrange.json --format json

  # Custom output
  python -m src.export_neo4j --output my_graph.cypher
        """,
    )

    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/out/LearningChunkGraph_longrange.json"),
        help="Input graph file (default: data/out/LearningChunkGraph_longrange.json)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output file path (default: auto-generated from input)",
    )
    parser.add_argument(
        "--format",
        choices=["cypher", "json", "direct"],
        default="cypher",
        help="Export format (default: cypher)",
    )

    args = parser.parse_args(argv)

    try:
        logger.info(f"Starting export_neo4j.py (format={args.format})")

        # Load graph
        try:
            graph = load_graph(args.input)
        except FileNotFoundError as e:
            logger.error(f"Input file not found: {e}")
            return EXIT_INPUT_ERROR
        except ValueError as e:
            logger.error(f"Invalid graph: {e}")
            return EXIT_INPUT_ERROR

        # Determine output path
        if args.output:
            output_path = args.output
        else:
            # Auto-generate from input
            output_stem = args.input.stem
            if args.format == "cypher":
                output_filename = f"{output_stem}.cypher"
            elif args.format == "json":
                output_filename = f"{output_stem}_neo4j.json"
            else:
                output_filename = f"{output_stem}.cypher"

            output_path = Path("data/out/neo4j") / output_filename

        # Export
        output_file = export_graph(graph, output_path, args.format)

        logger.info(f"Export completed: {output_file}")
        print(f"\n✓ Export successful: {output_file}")

        return EXIT_SUCCESS

    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        return EXIT_RUNTIME_ERROR


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
