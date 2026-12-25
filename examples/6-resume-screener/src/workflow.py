from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from .prompts import SYSTEM_PROMPT
from .schema import ResumeScore


def create_screener():
    llm = ChatOpenAI(model="gpt-4.1-nano", temperature=0)
    prompt = ChatPromptTemplate.from_messages([SYSTEM_PROMPT, ("human", "{input}")])
    return prompt | llm.with_structured_output(ResumeScore)


def screen(resume_text: str) -> ResumeScore:
    screener = create_screener()
    return screener.invoke(resume_text)
