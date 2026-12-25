from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI

from .prompts import RESEARCHER_SYSTEM
from .schema import ComplianceSummary


def run(regulation_text: str) -> ComplianceSummary:
    """
    Citation-grounded regulatory extractor: every obligation, deadline, and
    penalty in the output must cite its source article.

    Returns:
        ComplianceSummary with fully cited obligations, deadlines, and penalties
    """
    llm = ChatOpenAI(model="gpt-4.1-nano", temperature=0)
    researcher = llm.with_structured_output(ComplianceSummary)
    return researcher.invoke(
        [
            RESEARCHER_SYSTEM,
            HumanMessage(content="Regulation text to analyse:\n\n" + regulation_text),
        ]
    )
