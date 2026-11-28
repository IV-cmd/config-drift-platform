from typing import Annotated

from fastapi import Query

type Limit = Annotated[int, Query(ge=1, le=500)]
type Offset = Annotated[int, Query(ge=0)]
