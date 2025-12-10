from langchain_text_splitters.base import TextSplitter
from langchain_text_splitters import RecursiveCharacterTextSplitter
from typing import Any, List
from langchain_core.prompts import ChatPromptTemplate, FewShotChatMessagePromptTemplate
from langchain_core.language_models import BaseChatModel
import logging

from pydantic import BaseModel, Field

# reference: https://github.com/NirDiamant/RAG_Techniques/blob/main/all_rag_techniques/proposition_chunking.ipynb


class GradePropositions(BaseModel):
    """Grade a given proposition on accuracy, clarity, completeness, and conciseness"""

    accuracy: int = Field(
        description="Rate from 1-10 based on how well the proposition reflects the original text."
    )

    clarity: int = Field(
        description="Rate from 1-10 based on how easy it is to understand the proposition without additional context."
    )

    completeness: int = Field(
        description="Rate from 1-10 based on whether the proposition includes necessary details (e.g., dates, qualifiers)."
    )

    conciseness: int = Field(
        description="Rate from 1-10 based on whether the proposition is concise without losing important information."
    )


class GeneratePropositions(BaseModel):
    """List of all the propositions in a given document"""

    propositions: List[str] = Field(
        description="List of propositions (factual, self-contained, and concise information)"
    )


class PropositionSplitter(TextSplitter):
    """A text splitter that splits text into proopositions."""

    proposition_generator: BaseChatModel
    evaluator_generator: BaseChatModel
    evaluation_categories: List[str]
    thresholds: dict[str, int]

    def __init__(
        self,
        llm: BaseChatModel,
        logger: logging.Logger,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.proposition_generator = self._create_proposition_generator(llm)
        self.evaluator_generator = self._create_evaluator_generator(llm)
        self.evaluation_categories = [
            "accuracy",
            "clarity",
            "completeness",
            "conciseness",
        ]
        self.thresholds = {
            "accuracy": 7,
            "clarity": 7,
            "completeness": 7,
            "conciseness": 7,
        }
        self.logger = logger

    def _evaluate_proposition(
        self, proposition: str, original_text: str
    ) -> dict[str, int]:
        response = self.evaluator_generator.invoke(
            {
                "proposition": proposition,
                "original_text": original_text,
            }
        )

        scores = {
            "accuracy": response.accuracy,
            "clarity": response.clarity,
            "completeness": response.completeness,
            "conciseness": response.conciseness,
        }
        return scores

    def _passes_quality_check(self, scores):
        for category, score in scores.items():
            if score < self.thresholds[category]:
                return False
        return True

    def _create_evaluator_generator(self, llm: BaseChatModel) -> BaseChatModel:
        structured_llm = llm.with_structured_output(GradePropositions)

        evaluation_prompt_template = """
Please evaluate the following proposition based on the criteria below:
- **Accuracy**: Rate from 1-10 based on how well the proposition reflects the original text.
- **Clarity**: Rate from 1-10 based on how easy it is to understand the proposition without additional context.
- **Completeness**: Rate from 1-10 based on whether the proposition includes necessary details (e.g., dates, qualifiers).
- **Conciseness**: Rate from 1-10 based on whether the proposition is concise without losing important information.

Example:
Docs: In 1969, Neil Armstrong became the first person to walk on the Moon during the Apollo 11 mission.

Propositons_1: Neil Armstrong was an astronaut.
Evaluation_1: "accuracy": 10, "clarity": 10, "completeness": 10, "conciseness": 10

Propositons_2: Neil Armstrong walked on the Moon in 1969.
Evaluation_3: "accuracy": 10, "clarity": 10, "completeness": 10, "conciseness": 10

Propositons_3: Neil Armstrong was the first person to walk on the Moon.
Evaluation_3: "accuracy": 10, "clarity": 10, "completeness": 10, "conciseness": 10

Propositons_4: Neil Armstrong walked on the Moon during the Apollo 11 mission.
Evaluation_4: "accuracy": 10, "clarity": 10, "completeness": 10, "conciseness": 10

Propositons_5: The Apollo 11 mission occurred in 1969.
Evaluation_5: "accuracy": 10, "clarity": 10, "completeness": 10, "conciseness": 10

Format:
Proposition: "{proposition}"
Original Text: "{original_text}"
"""
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", evaluation_prompt_template),
                ("human", "{proposition}, {original_text}"),
            ]
        )

        return prompt | structured_llm

    def _create_proposition_generator(self, llm: BaseChatModel) -> BaseChatModel:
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
        return prompt | structured_llm

    def split_text(self, text: str) -> list[str]:
        recursive_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self._chunk_size,
            chunk_overlap=self._chunk_overlap,
        )

        chunks = recursive_splitter.split_text(text)

        propositions: List[str] = []
        for chunk in chunks:
            result = self.proposition_generator.invoke({"document": chunk})
            for proposition in result.propositions:
                scores = self._evaluate_proposition(str(proposition), chunk)
                if self._passes_quality_check(scores):
                    propositions.append(str(proposition))
                    self.logger.debug(
                        "Proposition passed quality check: %s with scores %s",
                        proposition,
                        scores,
                    )
                else:
                    self.logger.debug(
                        "Proposition did not pass quality check: %s with scores %s",
                        proposition,
                        scores,
                    )

        return propositions
