"""Explicit trusted-host assembly for tests of current NPC effect boundaries."""
from cognitive_world.cognition.action_expectation import ActionExpectationIssuer
from cognitive_world.runtime.write_fence import RuntimeWriteFence


def bind_selection_host(context, processor, loop, context_provider):
    # No substitute issuer or test-only capability: assemble the production B3
    # authority with the same canonical Stores, history, clock and write fence.
    if processor.persistence_trust is None:
        raise ValueError('fixture must explicitly supply persistence trust')
    fence = processor.write_fence or RuntimeWriteFence()
    processor.write_fence = loop.write_fence = loop.agent_turn.write_fence = fence
    fence._bind_event_history_verifier(history=context.event_history,
        codec=processor.persistence_codec, trust=processor.persistence_trust)
    issuer = ActionExpectationIssuer(context=context, fence=fence,
        trust=processor.persistence_trust, context_provider=context_provider)
    processor.action_expectations = loop.action_resolution_flow.action_expectations = issuer
    loop.agent_turn.action_expectation_issuer = issuer
    for agent in context.agent_registry.all_agents():
        cognition = context_provider(agent)
        if cognition.owner_id == agent.agent_id:
            cognition.bind_write_fence(fence)
    return issuer
