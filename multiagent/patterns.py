"""Multi-agent graph topologies, all built on Groq + LangGraph.

Each builder returns a compiled graph that streams with stream_mode="messages",
so the playground shows which node/agent is speaking (the multi-agent trace).

- reflect     generate -> critique -> revise (one cycle)
- debate      debater_a -> debater_b -> judge synthesis
- self_spawn  a supervisor that delegates subtasks to spawned worker agents

ponytail: reflect runs a single critique cycle; raise the loop count here if
answer quality needs it.
"""
from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, MessagesState, StateGraph


def _model_and_tools(agent):
    from agents.runner import make_model
    from agents.tools import build_tools

    return make_model(agent), build_tools(agent)


def build_pattern(agent, system: str):
    pattern = agent.pattern
    if pattern == "reflect":
        return _build_reflect(agent, system)
    if pattern == "debate":
        return _build_debate(agent, system)
    if pattern == "self_spawn":
        return _build_self_spawn(agent, system)
    raise ValueError(f"unknown pattern: {pattern}")


def _build_reflect(agent, system: str):
    model, _ = _model_and_tools(agent)

    def generate(state):
        msgs = [SystemMessage(system)] + state["messages"]
        return {"messages": [model.invoke(msgs)]}

    def reflect(state):
        critic = SystemMessage(
            "You are a critic. Briefly point out weaknesses in the previous answer "
            "and concrete ways to improve it."
        )
        resp = model.invoke([critic] + state["messages"])
        return {"messages": [HumanMessage(content="Critique: " + resp.content)]}

    def revise(state):
        msgs = [SystemMessage(system + " Improve your answer using the critique above.")]
        msgs += state["messages"]
        return {"messages": [model.invoke(msgs)]}

    g = StateGraph(MessagesState)
    g.add_node("generate", generate)
    g.add_node("reflect", reflect)
    g.add_node("revise", revise)
    g.add_edge(START, "generate")
    g.add_edge("generate", "reflect")
    g.add_edge("reflect", "revise")
    g.add_edge("revise", END)
    return g.compile()


def _build_debate(agent, system: str):
    model, _ = _model_and_tools(agent)

    def debater_a(state):
        s = SystemMessage(system + " You are Debater A: argue FOR, with the strongest points.")
        return {"messages": [model.invoke([s] + state["messages"])]}

    def debater_b(state):
        s = SystemMessage(system + " You are Debater B: give the opposing case to Debater A.")
        return {"messages": [model.invoke([s] + state["messages"])]}

    def judge(state):
        s = SystemMessage(
            "You are the judge. Weigh both arguments above and deliver a balanced, "
            "well-reasoned final synthesis."
        )
        return {"messages": [model.invoke([s] + state["messages"])]}

    g = StateGraph(MessagesState)
    g.add_node("debater_a", debater_a)
    g.add_node("debater_b", debater_b)
    g.add_node("judge", judge)
    g.add_edge(START, "debater_a")
    g.add_edge("debater_a", "debater_b")
    g.add_edge("debater_b", "judge")
    g.add_edge("judge", END)
    return g.compile()


def _build_self_spawn(agent, system: str):
    """A supervisor that spawns specialized worker agents and delegates to them."""
    from langgraph.prebuilt import create_react_agent
    from langgraph_supervisor import create_supervisor

    model, tools = _model_and_tools(agent)
    research_kinds = {"web_search", "wikipedia"}
    research = [t for t in tools if getattr(t, "name", "") in research_kinds]
    compute = [t for t in tools if getattr(t, "name", "") not in research_kinds]

    workers = []
    if research:
        workers.append(
            create_react_agent(
                model, research, name="researcher",
                prompt="You are a researcher. Use your tools to gather facts.",
            )
        )
    workers.append(
        create_react_agent(
            model, compute, name="worker",
            prompt="You are a worker. Execute calculations and tool calls.",
        )
    )

    workflow = create_supervisor(
        workers,
        model=model,
        prompt=(
            system + " You are a supervisor. Break the request into subtasks, delegate "
            "each to the most suitable worker, then combine their results into a final answer."
        ),
    )
    return workflow.compile()
