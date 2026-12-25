from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from .prompts import ICP_RUBRIC
from .schema import LeadScore


def create_workflow():
    """Return a runnable that scores a lead description against the ICP rubric."""
    llm = ChatOpenAI(model="gpt-4.1-nano")
    prompt = ChatPromptTemplate.from_messages([ICP_RUBRIC, ("human", "{input}")])
    return prompt | llm.with_structured_output(LeadScore)
