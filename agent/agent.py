
import json
from uuid import uuid4

from langchain.agents import create_agent
from langchain.messages import HumanMessage, SystemMessage
from langgraph.checkpoint.memory import InMemorySaver

from models import model
from tools import (
    calculate_right_refund,
    get_today_date,
    issue_refund_ticket,
    get_user_purchase_history,
)
from prompts import agent_system_prompt
from objects import Answer
from ticket_outcome import bind_customer_answer


# Stage 1: Agent with tools, but no structured response format
agent = create_agent(
    model=model,
    system_prompt=agent_system_prompt,
    tools=[
        calculate_right_refund,
        get_user_purchase_history,
        issue_refund_ticket,
        get_today_date,
    ],
    checkpointer=InMemorySaver(),
)


# Stage 2: Format the final response as JSON separately.
# No tools are attached to this request.
json_model = model.bind(
    response_format={"type": "json_object"}
)


def format_answer(text: str) -> Answer:
    messages = [
        SystemMessage(
            content=(
                "Convert the supplied assistant response into a JSON object "
                "matching this schema:\n"
                + json.dumps(Answer.model_json_schema())
                + "\nReturn only valid JSON. Preserve the meaning of the "
                "assistant response. Set conversation to true if the user "
                "needs to reply to continue the refund workflow; otherwise "
                "set it to false."
            )
        ),
        HumanMessage(content=text),
    ]

    result = json_model.invoke(messages)
    return Answer.model_validate_json(result.content)


def customer_answer(messages, non_ticket_text: str | None = None) -> Answer:
    """Report a ticket only from a confirmed tool result.

    Other turns still use format_answer. Unsupported issuance claims in the
    assistant prose or in that formatted answer are removed.
    """
    return bind_customer_answer(messages, format_answer, non_ticket_text)


def run_conversation():
    config = {
        "configurable": {"thread_id": str(uuid4())}
    }

    question = "I would like to request a refund"

    while True:
        print(f"\nYou: {question}")

        # First call: agent can use tools
        response = agent.invoke(
            {"messages": [HumanMessage(content=question)]},
            config=config,
        )

        # Ticket outcomes come from the tool messages. Other turns are formatted.
        structured_response = customer_answer(response["messages"])

        print(f"Assistant: {structured_response.answer}")

        if not structured_response.conversation:
            break

        question = input("Reply: ")

    print("The job is done!")


# if __name__ == "__main__":
#     run_conversation()
