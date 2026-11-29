from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Tuple

from core.game_state import GameState

Move = Tuple[int, int]


class BaseAI(ABC):
    """
    Tüm AI sınıfları için ortak arayüz.

    Her AI:
    - hangi sembolle oynadığını (X/O) bilir,
    - choose_move ile sıradaki hamleyi seçer,
    - nodes_expanded ile arama sırasında kaç düğüm gezdiğini tutabilir.
    """

    def __init__(self, symbol: str) -> None:
        assert symbol in ("X", "O")
        self.symbol: str = symbol
        self.nodes_expanded: int = 0

    @abstractmethod
    def choose_move(self, state: GameState) -> Move:
        """Verilen oyun durumunda oynamak için bir hamle döner."""
        raise NotImplementedError
