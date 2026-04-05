"""
Knowledge Graph Builder using NetworkX.

What is a knowledge graph?
  A graph is a collection of NODES (things) connected by EDGES (relationships).

  In ChoiceLunch:
    Nodes  → menu items, users, cuisines, allergens, flavors
    Edges  → "has_cuisine", "has_allergen", "prefers", "avoids", "ordered"

  Example:
    [Butter Chicken] --has_cuisine--> [indian]
    [Butter Chicken] --has_allergen-> [dairy]
    [Arjun]          --avoids------> [dairy]
    [Arjun]          --prefers-----> [spicy]
    [Arjun]          --ordered-----> [Butter Chicken]   (rating=5)

  Why is this useful?
    Given a user, we can traverse the graph to find:
    - What they prefer → items that match those preferences
    - What they avoid  → items to exclude
    - What's safe      → items with no overlapping allergens
    - What similar users ordered → collaborative filtering

NetworkX is a Python library for building and querying graphs.
"""

from collections import defaultdict

import networkx as nx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.models import MenuItemDB, UserDB, OrderDB


# Node type prefixes — keeps node IDs unique across types
# e.g. "item:Butter Chicken", "cuisine:indian", "user:abc123"
ITEM_PREFIX    = "item"
CUISINE_PREFIX = "cuisine"
ALLERGEN_PREFIX = "allergen"
FLAVOR_PREFIX  = "flavor"
USER_PREFIX    = "user"


def _nid(prefix: str, value: str) -> str:
    """Build a namespaced node ID. e.g. _nid('cuisine', 'indian') → 'cuisine:indian'"""
    return f"{prefix}:{value.lower()}"


async def build_graph(db: AsyncSession) -> nx.DiGraph:
    """
    Read all menu items, users, and orders from DB, build and return a directed graph.

    DiGraph = Directed Graph (edges have direction, like arrows).
    Direction matters: [item] → [cuisine], not [cuisine] → [item].

    Order edges added:
      [user] --ordered(rating, order_count)--> [item]
    These power the collaborative filtering in get_community_picks_for_user().
    """
    G = nx.DiGraph()

    # ----------------------------------------------------------------
    # 1. Add menu item nodes and their attribute edges
    # ----------------------------------------------------------------
    items_result = await db.execute(select(MenuItemDB).where(MenuItemDB.is_available == True))
    items = items_result.scalars().all()

    # Build a lookup: item_id → item_node_id (needed when adding order edges)
    item_node_by_id: dict[str, str] = {}

    for item in items:
        item_node = _nid(ITEM_PREFIX, item.name)
        item_node_by_id[item.item_id] = item_node

        # Add the item as a node, storing its full data as attributes
        G.add_node(item_node,
            type="menu_item",
            name=item.name,
            description=item.description,
            category=item.category,
            cuisine=item.cuisine,
            spice_level=item.spice_level,
            is_vegetarian=item.is_vegetarian,
            is_vegan=item.is_vegan,
            price_cents=item.price_cents,
            item_id=item.item_id,
        )

        # Edge: item → cuisine
        cuisine_node = _nid(CUISINE_PREFIX, item.cuisine)
        G.add_node(cuisine_node, type="cuisine", name=item.cuisine)
        G.add_edge(item_node, cuisine_node, relation="has_cuisine")

        # Edges: item → each allergen it contains
        for allergen in item.allergens:
            allergen_node = _nid(ALLERGEN_PREFIX, allergen)
            G.add_node(allergen_node, type="allergen", name=allergen)
            G.add_edge(item_node, allergen_node, relation="has_allergen")

        # Edge: item → spice band (none/mild/medium/hot)
        spice_label = _spice_label(item.spice_level)
        spice_node = _nid(FLAVOR_PREFIX, spice_label)
        G.add_node(spice_node, type="flavor", name=spice_label)
        G.add_edge(item_node, spice_node, relation="has_spice")

    # ----------------------------------------------------------------
    # 2. Add user nodes and their preference/avoidance edges
    # ----------------------------------------------------------------
    users_result = await db.execute(select(UserDB))
    users = users_result.scalars().all()

    user_ids_in_graph: set[str] = set()

    for user in users:
        user_node = _nid(USER_PREFIX, user.user_id)
        user_ids_in_graph.add(user.user_id)

        G.add_node(user_node,
            type="user",
            user_id=user.user_id,
            child_name=user.child_name,
            school=user.school,
            dietary_preference=user.dietary_preference,  # needed for similarity
        )

        # Edge: user → allergens they avoid
        for allergen in user.allergens:
            allergen_node = _nid(ALLERGEN_PREFIX, allergen)
            if not G.has_node(allergen_node):
                G.add_node(allergen_node, type="allergen", name=allergen)
            G.add_edge(user_node, allergen_node, relation="avoids")

        # Edge: user → flavor preferences
        for flavor in user.flavor_preferences:
            flavor_node = _nid(FLAVOR_PREFIX, flavor)
            if not G.has_node(flavor_node):
                G.add_node(flavor_node, type="flavor", name=flavor)
            G.add_edge(user_node, flavor_node, relation="prefers")

    # ----------------------------------------------------------------
    # 3. Add order edges — [user] --ordered(rating)--> [item]
    #
    # If a user ordered the same item multiple times we aggregate:
    #   avg_rating = mean of all rated orders (or None if none rated)
    #   order_count = total number of orders for that (user, item) pair
    # ----------------------------------------------------------------
    orders_result = await db.execute(select(OrderDB))
    orders = orders_result.scalars().all()

    # Group orders by (user_id, item_id)
    order_pairs: dict[tuple[str, str], list[int | None]] = defaultdict(list)
    for order in orders:
        order_pairs[(order.user_id, order.item_id)].append(order.rating)

    for (uid, iid), ratings in order_pairs.items():
        user_node = _nid(USER_PREFIX, uid)
        item_node = item_node_by_id.get(iid)

        # Skip if user or item not in graph (e.g. deleted)
        if not G.has_node(user_node) or item_node is None or not G.has_node(item_node):
            continue

        rated = [r for r in ratings if r is not None]
        avg_rating = round(sum(rated) / len(rated), 1) if rated else None

        G.add_edge(user_node, item_node,
            relation="ordered",
            rating=avg_rating,       # None or 1.0–5.0
            order_count=len(ratings),
        )

    return G


def get_safe_items_for_user(G: nx.DiGraph, user_id: str) -> list[dict]:
    """
    Traverse the graph to find menu items that are safe for a user.

    Logic:
      1. Find all allergens the user avoids
      2. Find all items that contain those allergens
      3. Return items that are NOT in that unsafe set
    """
    user_node = _nid(USER_PREFIX, user_id)

    if not G.has_node(user_node):
        return []

    # Get allergens this user avoids
    avoided_allergens = {
        neighbor
        for neighbor in G.successors(user_node)
        if G.nodes[neighbor].get("type") == "allergen"
    }

    # Get all menu item nodes
    all_items = [
        n for n, data in G.nodes(data=True)
        if data.get("type") == "menu_item"
    ]

    safe_items = []
    for item_node in all_items:
        # Get all allergen nodes this item connects to
        item_allergens = {
            neighbor
            for neighbor in G.successors(item_node)
            if G.nodes[neighbor].get("type") == "allergen"
        }

        # Item is safe if there's no overlap with user's avoided allergens
        if not item_allergens.intersection(avoided_allergens):
            safe_items.append(G.nodes[item_node])

    return safe_items


def get_preferred_items_for_user(G: nx.DiGraph, user_id: str) -> list[dict]:
    """
    From the safe items, further rank by user's flavor preferences.

    A "preferred" item is one that matches at least one of the user's
    stated flavor preferences (spicy, savory, mild, etc.)
    """
    user_node = _nid(USER_PREFIX, user_id)

    if not G.has_node(user_node):
        return []

    # What flavors does the user prefer?
    preferred_flavors = {
        neighbor
        for neighbor in G.successors(user_node)
        if G.nodes[neighbor].get("type") == "flavor"
    }

    safe_items = get_safe_items_for_user(G, user_id)

    # Score each safe item by how many of its flavors match user preferences
    scored = []
    for item_data in safe_items:
        item_node = _nid(ITEM_PREFIX, item_data["name"])
        item_flavors = {
            neighbor
            for neighbor in G.successors(item_node)
            if G.nodes[neighbor].get("type") == "flavor"
        }
        match_count = len(item_flavors.intersection(preferred_flavors))
        scored.append((match_count, item_data))

    # Sort: highest match first, then alphabetically
    scored.sort(key=lambda x: (-x[0], x[1]["name"]))
    return [item for _, item in scored]


def get_community_picks_for_user(G: nx.DiGraph, user_id: str, top_n: int = 5) -> list[dict]:
    """
    Collaborative filtering — find items popular with similar families.

    Algorithm:
      1. Compute Jaccard similarity between this user and every other user
         based on flavor preferences.
      2. Add a bonus if they share the same dietary preference.
      3. For each similar user, look at their ordered items (edge weight = rating).
      4. Aggregate: item_score += similarity × order_weight for every
         (similar_user, item) pair.
      5. Filter to items safe for the current user.
      6. Return top_n items sorted by community score.

    Jaccard similarity:
      |flavors_A ∩ flavors_B| / |flavors_A ∪ flavors_B|
      → 0.0 (nothing in common) to 1.0 (identical preferences)

    order_weight:
      avg_rating / 5.0  if the item was rated
      0.6               if ordered but not rated (neutral signal)

    Returns a list of item dicts with extra keys:
      community_score  — aggregated weighted score
      order_count      — total orders from similar families
      avg_community_rating — average star rating from similar families
    """
    user_node = _nid(USER_PREFIX, user_id)
    if not G.has_node(user_node):
        return []

    my_data = G.nodes[user_node]

    # My flavor preferences (as flavor node IDs for set ops)
    my_flavors = {
        n for n in G.successors(user_node)
        if G.nodes[n].get("type") == "flavor"
    }
    my_dietary = my_data.get("dietary_preference", "none")

    # Pre-compute safe item set for O(1) lookup
    safe_item_nodes = {
        _nid(ITEM_PREFIX, item["name"])
        for item in get_safe_items_for_user(G, user_id)
    }

    # --- Accumulate scores per item ---
    item_score:   dict[str, float] = defaultdict(float)
    item_ratings: dict[str, list[float]] = defaultdict(list)
    item_orders:  dict[str, int] = defaultdict(int)

    for other_node, other_data in G.nodes(data=True):
        if other_data.get("type") != "user":
            continue
        if other_node == user_node:
            continue

        # Jaccard similarity on flavor preferences
        other_flavors = {
            n for n in G.successors(other_node)
            if G.nodes[n].get("type") == "flavor"
        }

        union = my_flavors | other_flavors
        if not union:
            flavor_sim = 0.0
        else:
            flavor_sim = len(my_flavors & other_flavors) / len(union)

        # Bonus for same dietary preference (e.g. both vegetarian)
        other_dietary = other_data.get("dietary_preference", "none")
        dietary_bonus = 0.3 if (my_dietary == other_dietary and my_dietary != "none") else 0.0

        similarity = min(1.0, flavor_sim + dietary_bonus)
        if similarity <= 0:
            continue

        # Look at items this similar user ordered
        for item_node in G.successors(other_node):
            edge = G.edges[other_node, item_node]
            if edge.get("relation") != "ordered":
                continue
            if item_node not in safe_item_nodes:
                continue

            rating = edge.get("rating")  # None or 1.0–5.0
            order_weight = (rating / 5.0) if rating else 0.6
            count = edge.get("order_count", 1)

            item_score[item_node]  += similarity * order_weight * count
            item_orders[item_node] += count
            if rating:
                item_ratings[item_node].append(rating)

    if not item_score:
        return []

    # Build result list
    results = []
    for item_node, score in item_score.items():
        if not G.has_node(item_node):
            continue
        item_data = dict(G.nodes[item_node])
        ratings = item_ratings[item_node]
        item_data["community_score"]       = round(score, 3)
        item_data["community_order_count"] = item_orders[item_node]
        item_data["community_avg_rating"]  = round(sum(ratings) / len(ratings), 1) if ratings else None
        results.append(item_data)

    results.sort(key=lambda x: -x["community_score"])
    return results[:top_n]


def _spice_label(level: int) -> str:
    """Map numeric spice level to a label used as a flavor node."""
    return {1: "mild", 2: "mild", 3: "spicy", 4: "spicy", 5: "spicy"}.get(level, "mild")


def graph_summary(G: nx.DiGraph) -> dict:
    """Return a quick summary of what's in the graph."""
    node_types: dict[str, int] = {}
    for _, data in G.nodes(data=True):
        t = data.get("type", "unknown")
        node_types[t] = node_types.get(t, 0) + 1

    return {
        "total_nodes": G.number_of_nodes(),
        "total_edges": G.number_of_edges(),
        "nodes_by_type": node_types,
    }
