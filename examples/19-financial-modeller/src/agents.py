from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI

from .prompts import EXTRACTOR_SYSTEM
from .schema import FinancialAssumptions


def extract_assumptions(brief: str) -> FinancialAssumptions:
    """Extract structured financial assumptions from an unstructured business brief."""
    llm = ChatOpenAI(model="gpt-4.1-nano", temperature=0)
    chain = llm.with_structured_output(FinancialAssumptions)
    return chain.invoke([EXTRACTOR_SYSTEM, HumanMessage(content=brief)])
