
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

        # Extract the agent's final message
        final_message = response["messages"][-1]
        text = final_message.text

        # Second call: convert response into the Answer schema
        structured_response = format_answer(text)

        print(f"Assistant: {structured_response.answer}")

        if not structured_response.conversation:
            break

        question = input("Reply: ")

    print("The job is done!")


# if __name__ == "__main__":
#     run_conversation()
