"""
ChoiceLunch LangGraph Agent.

What is LangGraph?
  LangGraph lets you build agents as a graph of steps (nodes).
  The simplest pattern is a ReAct agent:

    Reason → Act → Observe → Reason → Act → ... → Answer

  The LLM reasons about the question, picks a tool (Act),
  reads the tool result (Observe), reasons again if needed,
  and finally produces an answer.

  Visually:
    [User question]
          ↓
    [LLM: which tool should I call?]
          ↓
    [Tool call] → [Tool result]
          ↓
    [LLM: do I need more info or can I answer?]
          ↓
    [Final answer to user]

We use `create_react_agent` from langgraph.prebuilt — it sets up
this loop automatically. We just provide the LLM and the tools.
"""

from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.config import settings
from app.agent.tools_registry import create_tools
from app.agent.langmem_store import load_user_memories, save_user_memories, get_all_memories
from app.db.models import UserDB

# Base system prompt — role and rules
_BASE_PROMPT = """
You are a friendly and knowledgeable school lunch assistant for ChoiceLunch.
Your job is to help parents choose safe and delicious lunches for their children.

You have access to tools that let you:
- Get safe, ranked lunch recommendations
- Check whether a specific item is safe for the child
- Get details about any menu item
- Get the child's order history — past orders, ratings, and spending
- Get community picks — what similar families are ordering (collaborative filtering)
- Update the child's preferences when the parent mentions a change

Guidelines:
- Always prioritize food safety. Never recommend items that contain the child's allergens.
- Be warm and friendly — you're talking to parents about their kids' meals.
- Keep answers concise and easy to read. Use bullet points when listing items.
- When recommending food, mention why it's a good fit (flavor match, safe, vegetarian, etc.)
- If a parent asks about a specific dish, use the tools to check and answer accurately.
- If a parent asks about past orders, order history, what was eaten, or ratings — use tool_get_order_history.
- If a parent asks what other families order, what's trending, or what similar kids eat — use tool_get_community_recommendations.
- Prices are in dollars.
- If a parent mentions that a preference has changed (e.g. "Arjun stopped eating meat",
  "he's now allergic to eggs"), call the update_child_preference tool immediately to
  save the change — do not just acknowledge it.
""".strip()


def build_system_prompt(profile: dict, memories: list[str] | None = None) -> str:
    """
    Build the full system prompt with profile and long-term memories injected.

    Three sections (all prepended to the base rules):
      1. CHILD PROFILE — structured data from UserDB (always accurate)
      2. LONG-TERM MEMORIES — unstructured observations from LangMem
      3. Base rules and guidelines

    Args:
        profile: dict with child_name, school, grade, allergens,
                 flavor_preferences, dietary_preference.
        memories: list of free-text memory strings from LangMem store.

    Returns:
        Full system prompt string.
    """
    if not profile:
        return _BASE_PROMPT

    allergens = ", ".join(profile["allergens"]) if profile["allergens"] else "none"
    flavors   = ", ".join(profile["flavor_preferences"]) if profile["flavor_preferences"] else "none"

    profile_section = f"""
CHILD PROFILE — already loaded, do NOT call get_user_profile:
  Name:               {profile["child_name"]}
  School:             {profile["school"]}, Grade {profile["grade"]}
  Allergens (AVOID):  {allergens}
  Flavor preferences: {flavors}
  Dietary preference: {profile["dietary_preference"]}
""".strip()

    # Long-term memories: things learned across past sessions
    if memories:
        memory_lines = "\n".join(f"  - {m}" for m in memories)
        memory_section = f"LONG-TERM MEMORIES (learned from past conversations):\n{memory_lines}"
    else:
        memory_section = ""

    parts = [profile_section]
    if memory_section:
        parts.append(memory_section)
    parts.append(_BASE_PROMPT)

    return "\n\n".join(parts)


async def _fetch_profile(user_id: str, db: AsyncSession) -> dict:
    """
    Load the child's structured profile from the DB.

    Returns a plain dict (not the ORM object) so it can be safely
    passed around and formatted into the system prompt.
    Returns an empty dict if the user is not found.
    """
    result = await db.execute(select(UserDB).where(UserDB.user_id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        return {}
    return {
        "child_name":         user.child_name,
        "school":             user.school,
        "grade":              user.grade,
        "allergens":          user.allergens,           # list via property
        "flavor_preferences": user.flavor_preferences,  # list via property
        "dietary_preference": user.dietary_preference,
    }


def create_agent(db: AsyncSession, user_id: str, profile: dict, memories: list[str] | None = None):
    """
    Build and return a LangGraph ReAct agent for the given user.

    Args:
        db:      Database session — passed to tools so they can query the DB.
        user_id: The child's profile ID — pre-filled into all tools.
        profile: Child's profile dict — baked into the system prompt so the
                 agent knows allergens/preferences without calling a tool.

    Returns:
        A compiled LangGraph agent ready to invoke.
    """
    llm = ChatOpenAI(
        model=settings.openai_model,
        api_key=settings.openai_api_key,
        temperature=0.3,
    )

    tools = create_tools(db, user_id)

    # Profile + long-term memories injected — agent starts fully informed
    system_prompt = build_system_prompt(profile, memories)

    agent = create_react_agent(
        model=llm,
        tools=tools,
        prompt=system_prompt,
    )

    return agent


async def run_agent(
    question: str,
    db: AsyncSession,
    user_id: str,
    history: list[dict] | None = None,
) -> str:
    """
    Run the agent with a user question and return the final text reply.

    Memory pipeline on every call:
      1. Fetch child's structured profile from DB → inject into system prompt
      2. Load LangMem memories from DB into the in-memory store
      3. Pull all memories → inject into system prompt as additional context
      4. Run agent (it may call tool_save_memory to record new observations)
      5. Save any new in-memory store entries back to DB

    Args:
        question: Natural language question from a parent.
        db:       Database session.
        user_id:  The child's profile ID.
        history:  Previous messages in this conversation (optional).

    Returns:
        The agent's final text response.
    """
    # 1. Structured profile — baked into system prompt
    profile = await _fetch_profile(user_id, db)

    # 2. Load persisted memories into the in-memory store
    await load_user_memories(user_id, db)

    # 3. Read all memories to inject into system prompt
    memories = get_all_memories(user_id)

    agent = create_agent(db, user_id, profile, memories)

    all_messages = (history or []) + [{"role": "user", "content": question}]

    result = await agent.ainvoke({"messages": all_messages})

    # 5. Persist any new memories the agent created to DB
    await save_user_memories(user_id, db)

    final_message = result["messages"][-1]
    return final_message.content
