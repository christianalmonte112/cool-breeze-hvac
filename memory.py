"""Remember the owner's Approve and Decline choices with Cognee.

The money decision is already saved before this module runs. Cognee only
stores and recalls words. If Cognee is missing, the key is blank, or a call
fails, these functions return without changing anything.
"""

import asyncio
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATASET = "cool_breeze_owner"


def _key() -> str:
    return os.environ.get("OPENAI_API_KEY", "").strip()


def _configure() -> bool:
    """Point Cognee at the same OpenAI key. Return False when it cannot be used."""
    key = _key()
    if not key:
        return False
    os.environ["LLM_API_KEY"] = key
    os.environ["LLM_PROVIDER"] = "openai"
    os.environ["LLM_MODEL"] = "openai/gpt-4o-mini"
    system_root = str(ROOT / ".cognee_system")
    data_root = str(ROOT / ".data_storage")
    os.environ["SYSTEM_ROOT_DIRECTORY"] = system_root
    os.environ["DATA_ROOT_DIRECTORY"] = data_root
    try:
        import cognee
    except Exception:
        return False
    try:
        cognee.config.set_llm_provider("openai")
        cognee.config.set_llm_model("openai/gpt-4o-mini")
        cognee.config.set_llm_api_key(key)
        cognee.config.system_root_directory(system_root)
        cognee.config.data_root_directory(data_root)
    except Exception:
        pass
    return True


def _run(result):
    """Run a Cognee coroutine, or return a plain result. Errors become None."""
    try:
        if not asyncio.iscoroutine(result):
            return result
        return asyncio.run(asyncio.wait_for(result, timeout=60))
    except Exception:
        return None


def decision_sentence(database, item: dict, choice: str) -> str:
    """One plain sentence, such as 'You declined QuickParts Supply last time.'"""
    target_id = item.get("target_id") or ""
    amount = f"${float(item.get('amount') or 0):,.2f}"
    verb = "approved" if choice == "approve" else "declined"
    name = target_id
    if target_id.startswith("BILL-"):
        bill = database.bills.find_one({"bill_id": target_id}) or {}
        name = bill.get("vendor") or name
    elif target_id.startswith("INV-"):
        invoice = database.invoices.find_one({"invoice_id": target_id}) or {}
        name = invoice.get("customer") or name
    reason = (item.get("reason") or "").strip()
    sentence = f"You {verb} {name} last time. {target_id} for {amount}."
    if reason:
        sentence += f" Reason: {reason}."
    return sentence


def remember_decision(database, item: dict, choice: str) -> None:
    """Save one owner decision. Failures stay inside this function."""
    try:
        text = decision_sentence(database, item, choice)
        if not text or not _configure():
            return
        import cognee

        _run(cognee.remember(text, dataset_name=DATASET, self_improvement=False))
    except Exception:
        return


def _lines(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [line.strip() for line in value.splitlines() if line.strip()]
    if isinstance(value, dict):
        for key in ("text", "content", "answer", "search_result", "result"):
            if value.get(key):
                return _lines(value[key])
        return []
    if isinstance(value, (list, tuple)):
        lines = []
        for item in value:
            lines.extend(_lines(item))
        return lines
    for attr in ("text", "content", "answer"):
        found = getattr(value, attr, None)
        if isinstance(found, str) and found.strip():
            return _lines(found)
    return []


def past_decisions() -> str:
    """Sentences Cognee has stored about earlier Approve and Decline clicks."""
    try:
        if not _configure():
            return ""
        import cognee

        try:
            from cognee import SearchType

            query_type = SearchType.CHUNKS
        except Exception:
            query_type = None

        async def _search():
            kwargs = {"datasets": [DATASET]}
            if query_type is not None:
                kwargs["query_type"] = query_type
            return await cognee.search(
                "What has the owner of Cool Breeze HVAC approved or declined?",
                **kwargs,
            )

        found = _lines(_run(_search()))
        unique = []
        for line in found:
            if line not in unique:
                unique.append(line)
        return "\n".join(unique)
    except Exception:
        return ""
