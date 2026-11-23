from pydantic import BaseModel, Field


class ProductChoice(BaseModel):
    product_id: str | None = Field(description="the product_id the customer asks for, or null if unclear")


class CategoryChoice(BaseModel):
    category: str | None = Field(description="the category name exactly as listed, or null if unclear")


class Answer(BaseModel):
    key: str
    value: str = Field(description="the customer's answer as stated, without changing numbers")


class ParsedAnswers(BaseModel):
    answers: list[Answer]
