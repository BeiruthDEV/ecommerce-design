from pydantic import BaseModel, ConfigDict

from app.money import Money


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    price: Money
    image_url: str | None
    stock: int
