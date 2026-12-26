from __future__ import annotations
from abc import ABC, abstractmethod
import random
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
        self.rng = random.Random()

    def _check_turn(self, state: GameState) -> None:
        if state.is_terminal():
            raise ValueError("The match has already finished.")
        if state.current_player != self.symbol:
            raise ValueError(f"Expected {self.symbol}'s turn, got {state.current_player}.")

    @abstractmethod
    def choose_move(self, state: GameState) -> Move:
        """Verilen oyun durumunda oynamak için bir hamle döner."""
        raise NotImplementedError
