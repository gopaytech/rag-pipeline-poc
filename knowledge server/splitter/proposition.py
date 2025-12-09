from langchain_text_splitters.base import TextSplitter
from langchain_text_splitters import RecursiveCharacterTextSplitter
from typing import Any, List
from langchain_core.prompts import ChatPromptTemplate, FewShotChatMessagePromptTemplate
from langchain_core.language_models import BaseChatModel


from pydantic import BaseModel, Field


class GeneratePropositions(BaseModel):
    """List of all the propositions in a given document"""

    propositions: List[str] = Field(
        description="List of propositions (factual, self-contained, and concise information)"
    )


class PropositionSplitter(TextSplitter):
    """A text splitter that splits text into proopositions."""

    def __init__(
        self,
        llm: BaseChatModel,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        structured_llm = llm.with_structured_output(GeneratePropositions)
        proposition_examples = [
            {
                "document": "In 1969, Neil Armstrong became the first person to walk on the Moon during the Apollo 11 mission.",
                "propositions": "['Neil Armstrong was an astronaut.', 'Neil Armstrong walked on the Moon in 1969.', 'Neil Armstrong was the first person to walk on the Moon.', 'Neil Armstrong walked on the Moon during the Apollo 11 mission.', 'The Apollo 11 mission occurred in 1969.']",
            },
        ]
        example_proposition_prompt = ChatPromptTemplate.from_messages(
            [
                ("human", "{document}"),
                ("ai", "{propositions}"),
            ]
        )

        few_shot_prompt = FewShotChatMessagePromptTemplate(
            example_prompt=example_proposition_prompt,
            examples=proposition_examples,
        )

        system = """Please break down the following text into simple, self-contained propositions. Ensure that each proposition meets the following criteria:

    1. Express a Single Fact: Each proposition should state one specific fact or claim.
    2. Be Understandable Without Context: The proposition should be self-contained, meaning it can be understood without needing additional context.
    3. Use Full Names, Not Pronouns: Avoid pronouns or ambiguous references; use full entity names.
    4. Include Relevant Dates/Qualifiers: If applicable, include necessary dates, times, and qualifiers to make the fact precise.
    5. Contain One Subject-Predicate Relationship: Focus on a single subject and its corresponding action or attribute, without conjunctions or multiple clauses."""
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", system),
                few_shot_prompt,
                ("human", "{document}"),
            ]
        )

        self.proposition_generator = prompt | structured_llm

    def split_text(self, text: str) -> list[str]:
        recursive_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self._chunk_size,
            chunk_overlap=self._chunk_overlap,
        )

        chunks = recursive_splitter.split_text(text)

        propositions: List[str] = []
        for chunk in chunks:
            result = self.proposition_generator.invoke({"document": chunk})
            propositions.extend(result.propositions)

        return propositions
