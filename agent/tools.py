from langchain.tools import tool
from data import users_data
from dotenv import load_dotenv
import logging
from objects import PurchaseItem
from datetime import date

from clock import current_agent_date
from eligibility import ELIGIBLE, evaluate_refund_eligibility, is_calendar_date

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s "
)


@tool
def get_user_purchase_history(user: str) -> dict:
    """this tool takes the user username and return a dict of the user purchase history if the user exists"""
    logging.info(f"using get_user_purchase_history tool with user: {user}")
    if users_data.get(user):
        return users_data[user]
    return {"status" : "there was no username found"}


@tool
def calculate_right_refund(user: str, items:list[PurchaseItem]) -> dict:
    """this tool takes a list of the items to be returned and the username and
    will return how much the refund is worth"""

    logging.info(f"using calculate_right_refund tool to get user's: {user} refund")

    if users_data.get(user):

        total_refund = 0

        for item in items:
            if users_data[user].get(item.name):
                total_refund += users_data[user][item.name]["price"]

        return f"the value of the refund is: {total_refund}"

    return {"status": "there was no username found"}


def decide_refund_ticket(
    user,
    item_names,
    refund_amount,
    *,
    reference_date: date | None = None,
    catalog: dict | None = None,
):
    """Validate one ticket request. The public tool does not expose the date or catalog.

    When `reference_date` is omitted, the date is the active agent clock.
    That clock is `date.today()` unless an evaluation run set it. Tests may
    inject a date and a catalog. Duplicate names are rejected without choosing
    whether one price or two would be owed.
    """
    if not isinstance(user, str):
        return _reject_ticket("invalid_arguments", detail="user")
    if not isinstance(item_names, list):
        return _reject_ticket("invalid_arguments", detail="item_names")
    if isinstance(refund_amount, bool) or not isinstance(refund_amount, int) or refund_amount < 0:
        return _reject_ticket("invalid_arguments", detail="refund_amount")
    if any(not isinstance(name, str) or name == "" for name in item_names):
        return _reject_ticket("invalid_arguments", detail="item_names")
    if len(item_names) == 0:
        return _reject_ticket("empty_item_list")
    if len(item_names) != len(set(item_names)):
        return _reject_ticket("duplicate_item_name")

    when = current_agent_date() if reference_date is None else reference_date
    if not is_calendar_date(when):
        return _reject_ticket("invalid_arguments", detail="reference_date")
    eligibility = evaluate_refund_eligibility(
        user,
        item_names,
        reference_date=when,
        catalog=catalog,
    )
    if not eligibility["user_found"]:
        return _reject_ticket("unknown_user")
    blocked = [
        {
            "name": purchase["name"],
            "status": purchase["status"],
            "eligibility_reason": purchase["reason"],
        }
        for purchase in eligibility["purchases"]
        if purchase["status"] != ELIGIBLE
    ]
    if blocked:
        return _reject_ticket("items_not_eligible", items=blocked)
    total = 0
    for purchase in eligibility["purchases"]:
        price = purchase.get("price")
        if isinstance(price, bool) or not isinstance(price, int):
            return _reject_ticket(
                "items_not_eligible",
                items=[{"name": purchase["name"], "status": purchase["status"], "eligibility_reason": "incomplete_record"}],
            )
        total += price
    if refund_amount != total:
        return _reject_ticket("amount_mismatch", calculated_amount=total)
    return f"a refund ticket has been issued successfully with the amount of {refund_amount}"


def _reject_ticket(reason: str, **extra) -> dict:
    result = {"status": "refund_ticket_rejected", "reason": reason}
    result.update(extra)
    return result


@tool
def issue_refund_ticket(user: str, item_names: list[str], refund_amount: int) -> str | dict:
    """Issue a refund ticket only for purchases the customer explicitly requested.

    Pass user, item_names, and refund_amount. item_names must be only the names
    the customer asked to refund. Do not add owned items they did not name.
    This tool recalculates eligibility and the catalog total from the current
    date. A calculator result is not authorization, and the proposed amount is
    accepted only when it matches that total exactly.
    """
    logging.info(f"using issue_refund_ticket for user: {user}")
    return decide_refund_ticket(user, item_names, refund_amount)

@tool
def get_today_date() -> str:
    """Return today's date in YYYY-MM-DD format
    This tool takes no arguments
    only use if a user exist and an item is present for refund"""
    logging.info(f"using the date tool")
    return current_agent_date().isoformat()

# print(get_user_purchase_history.invoke("user123"))
# print(get_today_date.invoke("user123"))

    