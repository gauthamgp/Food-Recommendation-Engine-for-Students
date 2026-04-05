"""
Graph visualization API.

GET /graph       → serves the interactive HTML page
GET /graph/data  → returns {nodes, edges, summary} JSON for the vis.js renderer
"""

from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.graph.builder import build_graph, graph_summary

router = APIRouter(prefix="/graph", tags=["Graph"])

_STATIC_DIR = Path(__file__).parent.parent / "static"


@router.get("", response_class=FileResponse, include_in_schema=False)
async def graph_page():
    """Serve the interactive graph visualization page."""
    return FileResponse(_STATIC_DIR / "graph.html")


@router.get("/data")
async def graph_data(db: AsyncSession = Depends(get_db)):
    """
    Return the full knowledge graph as vis.js-compatible {nodes, edges} JSON.

    Node groups (used for colour coding):
      menu_item, user, allergen, flavor, cuisine

    Edge relations:
      has_cuisine, has_allergen, has_spice, avoids, prefers, ordered
    """
    G = await build_graph(db)
    summary = graph_summary(G)

    # ---- nodes ----
    nodes = []
    for node_id, data in G.nodes(data=True):
        node_type = data.get("type", "unknown")

        # Human-readable label
        if node_type == "menu_item":
            label = data.get("name", node_id)
            title = (
                f"<b>{label}</b><br>"
                f"Cuisine: {data.get('cuisine', '?')}<br>"
                f"Price: ${data.get('price_cents', 0)/100:.2f}<br>"
                f"Veg: {'yes' if data.get('is_vegetarian') else 'no'}"
            )
        elif node_type == "user":
            label = data.get("child_name", node_id)
            title = (
                f"<b>{label}</b><br>"
                f"Diet: {data.get('dietary_preference', 'none')}"
            )
        else:
            label = data.get("name", node_id.split(":", 1)[-1])
            title = f"<b>{node_type}</b>: {label}"

        nodes.append({
            "id":    node_id,
            "label": label,
            "title": title,   # shown on hover
            "group": node_type,
        })

    # ---- edges ----
    edges = []
    for src, dst, data in G.edges(data=True):
        relation = data.get("relation", "")
        label = relation

        # For ordered edges, annotate with rating/count
        if relation == "ordered":
            rating = data.get("rating")
            count  = data.get("order_count", 1)
            label  = f"ordered×{count}"
            if rating:
                label += f" ★{rating}"

        edges.append({
            "from":   src,
            "to":     dst,
            "label":  label,
            "arrows": "to",
            "title":  f"relation: {relation}",
        })

    return {"nodes": nodes, "edges": edges, "summary": summary}
