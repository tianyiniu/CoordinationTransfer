"""Opt-in I/O for the coordination search. No changes to the upstream simulator or scores."""

import json
import re

import LiteralMessagePassing as lmp


VERSION = "stable-v1"


def parse_messages(text):
    """Read the final complete JSON object, preserving JSON escapes and the official value types."""
    # Match the benchmark's last closing brace, even when a repeated generation
    # trails off mid-object. Never fall back past an invalid closed object.
    decoder = json.JSONDecoder()
    start = text.find("{")
    last = text.rfind("}")
    while 0 <= start < last:
        try:
            obj, end = decoder.raw_decode(text, start)
        except (ValueError, RecursionError):
            start = text.find("{", start + 1)
            continue
        if end == last + 1:
            if all(k in lmp.names and isinstance(v, str) for k, v in obj.items()):
                return obj
            return None
        start = text.find("{", end)
    return None


def parse_answer(text, options):
    """Require a terminal heading and a single, complete option, never a name prefix."""
    text = text.rstrip().removesuffix("```").rstrip().replace("```### Final Answer", "### Final Answer")
    match = re.search(
        r"(?:^|\n)[ \t]*### Final Answer(?:[ \t]+###[ \t\r\n]+|[ \t]*\r?\n\s*)"
        r"([^\r\n]+?)\s*\Z",
        text,
    )
    if match and match[1] in options:
        return match[1]
    return None


class StableIO:
    """Override only formatting and parsing. Keep one retry, the same rounds and the same scoring."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        template = self.bootstrap_template.template
        example = '"Bob": "Message that will be sent to Bob.",'
        if example not in template:
            raise ValueError("AgentsNet JSON example changed. Check the stable protocol.")
        self.bootstrap_template = lmp.PromptTemplate.from_template(template.replace(example, example[:-1]))
        self.deliveries = {self.graph.nodes[i]["name"]: [] for i in self.graph.nodes}

    async def message_passing(self, node_id, rounds_left, messages):
        # Store actual deliveries. A legal message can include blank lines or simulator-like text.
        self.deliveries[self.graph.nodes[node_id]["name"]].append(dict(messages))
        return await super().message_passing(node_id, rounds_left, messages)

    def parse_answer(self, node, message):
        return parse_answer(message, self.get_valid_answers(node))

    async def parse_response_to_dict(self, message_dict, node_id, last_round=False):
        raw = message_dict[-1]["data"]["content"]
        result = self.parse_answer(node_id, raw) if last_round else parse_messages(raw)
        if result is not None:
            return result, None
        return None, self._retry_format(node_id, last_round)

    async def _retry_format(self, node, final):
        self.num_fallbacks[node] += 1
        if final:
            options = ", ".join(self.get_valid_answers(node))
            prompt = (
                "Your answer could not be parsed. Return exactly two lines. On the first line write "
                f"### Final Answer ### and on the second line write exactly one of these options: {options}. "
                "Do not include punctuation after the option or any additional text."
            )
        else:
            neighbors = ", ".join(self.graph.nodes[i]["name"] for i in self.graph.neighbors(node))
            prompt = (
                "Your messages could not be parsed into JSON. Return only one valid JSON object mapping "
                f"neighbor names to message strings. Your neighbors are {neighbors}. "
                "Use double quotes, escape newlines, and omit trailing commas. Use {} for no messages."
            )
        response = await self.app.ainvoke(
            {"messages": [lmp.HumanMessage(content=prompt)]}, config={"configurable": {"thread_id": str(node)}}
        )
        self.chat_history[node] = lmp.messages_to_dict(response["messages"])
        raw = self.chat_history[node][-1]["data"]["content"]
        if final:
            answer = self.parse_answer(node, raw)
            if answer is None:
                self.num_failed_answer_parsings_after_retry[node] += 1
            return answer
        messages = parse_messages(raw)
        if messages is None:
            self.num_failed_json_parsings_after_retry[node] += 1
            return {}
        return messages
