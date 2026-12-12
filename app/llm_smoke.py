from app import llm

r = llm.chat([{"role": "user", "content": "Say hello in one short sentence."}])
print("CHAT:", r["text"], f"({r['latency']:.1f}s)")

tools = [{"type": "function", "function": {
    "name": "get_order",
    "description": "Look up an order by its numeric ID.",
    "parameters": {"type": "object",
                   "properties": {"order_id": {"type": "integer"}},
                   "required": ["order_id"]}}}]
r = llm.chat([{"role": "user", "content": "Where is my order 1042?"}], tools=tools)
print("TOOL CALLS:", r["tool_calls"])