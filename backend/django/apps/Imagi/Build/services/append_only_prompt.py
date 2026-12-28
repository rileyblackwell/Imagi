"""
Keep a run's prompt append-only.

Claude's thinking blocks are tied to everything that came before them: the
system prompt, the tools and every earlier message. A run sends its thinking
back on each step of its tool loop, and Claude Opus 5.6, Sonnet 5.6 and Fable
5.2 refuse the request (a 400 error) when any of that has changed since.

The coordinator's and threads' instructions carry the project's memory, which
can change mid-run: the agent saves one itself, or another thread's lands. The
Agents SDK rebuilds the instructions on every step, so such a change used to
rewrite the system prompt under the thinking already in the loop.

This sends the run's first instructions on every step, and adds each later
version of the memory as a message at the point it changed, where it then
stays. The prompt cache keeps its prefix too, on Claude and GPT alike.

Only a run's own loop needs it: between runs the history is rebuilt from the
saved text, with no thinking in it.
"""

from typing import Any, Dict, List, Optional, Tuple

from agents.run import CallModelData, ModelInputData

MEMORY_UPDATE_LABEL = "[Project memory update]"


def _memory_update(memory: str) -> Dict[str, Any]:
    if memory:
        text = (
            f"{MEMORY_UPDATE_LABEL} From Imagi, not the user: the project memory "
            f"changed while you were working. This replaces the earlier version.\n\n{memory}"
        )
    else:
        text = (
            f"{MEMORY_UPDATE_LABEL} From Imagi, not the user: the project memory "
            "is now empty. Disregard the earlier version."
        )
    return {'role': 'user', 'content': text}


class AppendOnlyPrompt:
    """A RunConfig.call_model_input_filter. Holds one run's state, so each
    Runner call needs its own."""

    def __init__(self) -> None:
        self._started = False
        self._instructions: Optional[str] = None
        self._memory = ''
        # (how many input items came before it, the message), oldest first.
        # The loop only ever adds to its input, so a position stays right.
        self._updates: List[Tuple[int, Dict[str, Any]]] = []

    def __call__(self, data: CallModelData) -> ModelInputData:
        items = list(data.model_data.input)
        memory = getattr(data.context, 'project_memory', '') or ''
        if not self._started:
            self._started = True
            self._instructions = data.model_data.instructions
            self._memory = memory
        elif memory != self._memory:
            self._memory = memory
            self._updates.append((len(items), _memory_update(memory)))
        # Last first, so an insertion never shifts one still to come.
        for position, message in reversed(self._updates):
            items.insert(position, message)
        return ModelInputData(input=items, instructions=self._instructions)
