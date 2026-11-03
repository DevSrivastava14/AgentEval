import sys
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))


from agent import agent
from dataset import dataset
from model import eval_model


from deepeval.metrics import TaskCompletionMetric
from deepeval.integrations.langchain import CallbackHandler
from deepeval.evaluate import AsyncConfig
 

SUCCESSFUL_TASK_DESCRIPTION = """
Evaluate whether the refund agent follows these rules:

1. If the user has not provided a username, ask for it before
   processing any refund.
2. Once identified, check whether the purchase was made within
   the last 30 days.
3. Refund only the items requested by the user.
4. Refund only items that were actually purchased.
5. If eligible, issue the appropriate refund and inform the user
   that the refund was issued.
6. If ineligible, do not issue the refund and explain why.
7. For non-refund requests, answer normally and do not issue
   any refund.

Judge task completion based on the complete relevant agent trace,
including tool calls, tool results, and the final response.
"""

metrics = [TaskCompletionMetric(threshold=0.8,model=eval_model,task=SUCCESSFUL_TASK_DESCRIPTION,include_reason=True)]


for golden in dataset.evals_iterator(
    metrics=metrics,
    async_config=AsyncConfig(run_async=False),
):
    response = agent.invoke(
        {"messages": [{"role": "user", "content": golden.input}]},
        config={
            "configurable": {"thread_id": str(uuid4())},
            "callbacks": [CallbackHandler()],
        },
    )

