from __future__ import annotations
from math import inf
from typing import Tuple, List

from core.game_state import GameState, Move
from ai.base_ai import BaseAI


class MinimaxAI(BaseAI):
    """
    Tic Tac Toe Arena için Pure Minimax AI.

    Not:
    - Erken galibiyetlerin pozitif, erken mağlubiyetlerin negatif skoru daha büyüktür.
      Beraberlik 0 puandır.
    - Çok uzun oyun / sonsuz döngü ihtimaline karşı
      bir max_depth sınırı kullanıyoruz.
      Depth limit'e gelindiğinde non-terminal state'leri 0 ile değerlendiriyoruz
      (yani heuristicsiz, tamamen "neutral" skor).
    """

    def __init__(self, symbol: str, max_depth: int = 9) -> None:
        super().__init__(symbol)
        if type(max_depth) is not int or max_depth < 1:
            raise ValueError("max_depth must be a positive integer.")
        self.max_depth: int = max_depth
        self._scores = {}

    # --- Dışarıdan çağrılacak ana fonksiyon ---
    def choose_move(self, state: GameState) -> Move:
        """
        Verilen GameState için en iyi hamleyi seçer.
        Burada self.symbol AI'nin sembolü (X veya O).
        state.current_player'ın da bu sembol olması gerekir.
        """
        self._check_turn(state)

        self.nodes_expanded = 0
        self._scores.clear()
        best_score = -inf
        best_moves: List[Move] = []

        legal_moves = state.get_legal_moves()
        if not legal_moves:
            raise ValueError("No legal moves available for MinimaxAI.")

        for move in legal_moves:
            # Bu hamleyi simüle eden yeni bir state oluştur
            next_state = state.clone()
            next_state.apply_move(move)

            # Hamleden sonra sıra rakibe geçti
            # Rakip AI'yi minimize etmeye çalışır
            score = self._minimax(
                state=next_state,
                depth=self.max_depth - 1,
                maximizing_player=(next_state.current_player == self.symbol),
            )

            # En iyi skoru ve hamleleri güncelle
            if score > best_score:
                best_score = score
                best_moves = [move]
            elif score == best_score:
                best_moves.append(move)

        # Aynı skora sahip birden fazla hamle varsa, rastgele seç
        chosen_move = self.rng.choice(best_moves)
        # print(f"[Minimax] Best score: {best_score}, chosen move: {chosen_move}, nodes: {self.nodes_expanded}")
        return chosen_move

    # --- Minimax'in recursive kısmı ---
    def _minimax(self, state: GameState, depth: int, maximizing_player: bool) -> float:
        # Aynı tahta farklı silinme sıralarına sahip olabilir.
        key = (
            depth, state.current_player, state.move_count,
            tuple(map(tuple, state.board)), tuple(state.moves_x), tuple(state.moves_o),
        )
        if key not in self._scores:
            self._scores[key] = self._search(state, depth, maximizing_player)
        return self._scores[key]

    def _search(self, state: GameState, depth: int, maximizing_player: bool) -> float:
        self.nodes_expanded += 1

        # Önce terminal durum kontrolü
        winner = state.check_winner()
        if winner is not None:
            # Erken galibiyeti ve kaçınılmazsa geç mağlubiyeti tercih et.
            terminal_score = 1 + max(depth, 0)
            return terminal_score if winner == self.symbol else -terminal_score

        # Klasik draw durumu (tahta dolu -> is_terminal True olur)
        if state.is_terminal():
            return 0.0

        # Derinlik sınırına geldiysek, neutral değerlendirme (Pure Minimax)
        if depth <= 0:
            return 0.0

        legal_moves = state.get_legal_moves()
        if not legal_moves:
            # Hiç hamle yoksa, bunu da draw olarak ele alalım
            return 0.0

        if maximizing_player:
            best_value = -inf
            for move in legal_moves:
                next_state = state.clone()
                next_state.apply_move(move)
                value = self._minimax(
                    state=next_state,
                    depth=depth - 1,
                    maximizing_player=(next_state.current_player == self.symbol),
                )
                if value > best_value:
                    best_value = value
            return best_value
        else:
            best_value = inf
            for move in legal_moves:
                next_state = state.clone()
                next_state.apply_move(move)
                value = self._minimax(
                    state=next_state,
                    depth=depth - 1,
                    maximizing_player=(next_state.current_player == self.symbol),
                )
                if value < best_value:
                    best_value = value
            return best_value


# Küçük bir test (terminalden çalıştırırsan)
if __name__ == "__main__":
    # Boş bir oyun, X'in sırası, X = AI
    state = GameState.new_game(start_player="X")
    ai = MinimaxAI(symbol="X", max_depth=4)

    print("Initial board:")
    state.pretty_print()
    move = ai.choose_move(state)
    print(f"Minimax chose move: {move}, nodes expanded: {ai.nodes_expanded}")

    state.apply_move(move)
    print("Board after AI move:")
    state.pretty_print()
