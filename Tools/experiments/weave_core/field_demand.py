"""Independent obligations on a source field. Consumers join them with |."""
from enum import IntFlag


class Demand(IntFlag):
    VALIDATE = 1
    VALUE = 2
    SPELLING = 4


CHECK_ONLY = Demand.VALIDATE
READ_VALUE = Demand.VALIDATE | Demand.VALUE
KEEP_TEXT = Demand.VALIDATE | Demand.SPELLING
