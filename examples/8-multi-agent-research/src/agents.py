from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from .prompts import RESEARCHER_SYSTEM, SUPERVISOR_SYSTEM, WRITER_SYSTEM
from .schema import ResearchFindings, WrittenBrief


def create_supervisor(llm: ChatOpenAI):
    """Returns a chain that refines a vague topic into a focused research question."""
    prompt = ChatPromptTemplate.from_messages([SUPERVISOR_SYSTEM, ("human", "{input}")])
    return prompt | llm


def create_researcher(llm: ChatOpenAI):
    """Returns a chain that produces structured ResearchFindings from a question."""
    prompt = ChatPromptTemplate.from_messages([RESEARCHER_SYSTEM, ("human", "{input}")])
    return prompt | llm.with_structured_output(ResearchFindings)


def create_writer(llm: ChatOpenAI):
    """Returns a chain that turns research findings into an executive WrittenBrief."""
    prompt = ChatPromptTemplate.from_messages([WRITER_SYSTEM, ("human", "{input}")])
    return prompt | llm.with_structured_output(WrittenBrief)
