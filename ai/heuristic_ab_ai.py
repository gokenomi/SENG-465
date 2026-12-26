from __future__ import annotations
from math import inf
from typing import Tuple, List
import time

from core.game_state import GameState, MAX_MARKS, Move, WIN_LINES
from ai.base_ai import BaseAI


class HeuristicAlphaBetaAI(BaseAI):
    """
    Tic Tac Toe Arena için Heuristic Alpha-Beta Pruning AI.
    
    Özellikler:
    - Depth-limited search ile performans optimizasyonu
    - Heuristic evaluation function (terminal olmayan state'ler için)
    - Move ordering: center > corners > edges (pruning verimliliği için)
    - Alpha-beta pruning ile arama ağacı budanır
    
    Heuristic Features:
    - 2-in-a-row (kazanma potansiyeli): +10
    - Opponent 2-in-a-row (bloke etme): -12 (savunma öncelikli)
    - 1-in-a-row: +1 / -1
    - Center control: +2, corners: +1
    """
    
    WIN_SCORE = 100000  # Terminal states heuristic'leri domine etmeli
    
    def __init__(self, symbol: str, depth_limit: int = 6) -> None:
        super().__init__(symbol)
        if type(depth_limit) is not int or depth_limit < 1:
            raise ValueError("depth_limit must be a positive integer.")
        self.depth_limit: int = depth_limit
        self.max_time_seconds: float = 30.0  # Safety timeout
        self.start_time: float = 0.0
    
    def choose_move(self, state: GameState) -> Move:
        """En iyi hamleyi seçer (alpha-beta pruning ile)."""
        self._check_turn(state)
        
        self.nodes_expanded = 0
        self.start_time = time.perf_counter()
        
        _, move = self._alpha_beta(
            state=state,
            depth=self.depth_limit,
            alpha=-inf,
            beta=inf,
            maximizing_player=True
        )
        
        if move is None:
            raise RuntimeError("Search ended without a legal move.")
        
        return move
    
    def _alpha_beta(
        self,
        state: GameState,
        depth: int,
        alpha: float,
        beta: float,
        maximizing_player: bool
    ) -> Tuple[float, Move | None]:
        """Alpha-beta pruning ile minimax search."""
        self.nodes_expanded += 1
        
        # Timeout kontrolü
        if time.perf_counter() - self.start_time > self.max_time_seconds:
            raise TimeoutError(f"AI search exceeded {self.max_time_seconds}s timeout")
        
        # Erken galibiyeti, kaçınılmaz yenilgide ise daha geç kaybetmeyi tercih et.
        winner = state.check_winner()
        if winner is not None:
            score = self.WIN_SCORE + depth
            return (score if winner == self.symbol else -score), None
        if state.at_move_limit():
            return 0.0, None
        if depth <= 0:
            return self._evaluate(state), None
        
        legal_moves = state.get_legal_moves()
        if not legal_moves:
            return self._evaluate(state), None
        
        # Move ordering: center > corners > edges (alpha-beta verimliliği için)
        legal_moves = self._order_moves(legal_moves)
        
        best_move = None
        
        if maximizing_player:
            value = -inf
            for move in legal_moves:
                child = state.clone()
                child.apply_move(move)
                
                score, _ = self._alpha_beta(
                    state=child,
                    depth=depth - 1,
                    alpha=alpha,
                    beta=beta,
                    maximizing_player=(child.current_player == self.symbol)
                )
                
                if score > value:
                    value = score
                    best_move = move
                
                alpha = max(alpha, value)
                if alpha >= beta:
                    break  # Beta cutoff
            
            return value, best_move
        else:
            value = inf
            for move in legal_moves:
                child = state.clone()
                child.apply_move(move)
                
                score, _ = self._alpha_beta(
                    state=child,
                    depth=depth - 1,
                    alpha=alpha,
                    beta=beta,
                    maximizing_player=(child.current_player == self.symbol)
                )
                
                if score < value:
                    value = score
                    best_move = move
                
                beta = min(beta, value)
                if alpha >= beta:
                    break  # Alpha cutoff
            
            return value, best_move
    
    def _evaluate(self, state: GameState) -> float:
        """
        Heuristic evaluation function.
        Terminal state'ler için WIN_SCORE döner.
        Non-terminal state'ler için features bazlı skor hesaplar.
        """
        # Terminal kontrolü
        winner = state.check_winner()
        if winner == self.symbol:
            return self.WIN_SCORE
        elif winner is not None:
            return -self.WIN_SCORE
        
        if state.is_terminal():  # Draw
            return 0.0
        
        # Silinecek taş halen kareyi kapatır, ancak bir sonraki üçlüye katılamaz.
        expiring = {queue[0] for queue in (state.moves_x, state.moves_o) if len(queue) == MAX_MARKS}
        score = 0
        for line in WIN_LINES:
            if any(cell in expiring for cell in line):
                continue
            marks = [state.board[r][c] for r, c in line]
            own = marks.count(self.symbol)
            other = 3 - marks.count(None) - own
            if own and not other:
                score += 10 if own == 2 else 1
            elif other and not own:
                score -= 12 if other == 2 else 1

        for r, c, weight in [(1, 1, 2), (0, 0, 1), (0, 2, 1), (2, 0, 1), (2, 2, 1)]:
            mark = state.board[r][c]
            if mark and (r, c) not in expiring:
                score += weight if mark == self.symbol else -weight
        return float(score)

    def _order_moves(self, moves: List[Move]) -> List[Move]:
        """
        Move ordering: center > corners > edges.
        Alpha-beta pruning verimliliği için önemli.
        """
        def priority(move: Move) -> int:
            r, c = move
            if (r, c) == (1, 1):  # Center
                return 3
            if (r, c) in [(0, 0), (0, 2), (2, 0), (2, 2)]:  # Corners
                return 2
            return 1  # Edges
        
        return sorted(moves, key=priority, reverse=True)


# Test kodu
if __name__ == "__main__":
    from core.game_state import GameState
    
    state = GameState.new_game(start_player="X")
    ai = HeuristicAlphaBetaAI(symbol="O", depth_limit=6)
    
    # Birkaç hamle oyna
    state.apply_move((1, 1))  # X center'a
    print("After X plays center:")
    state.pretty_print()
    
    move = ai.choose_move(state)
    print(f"\nHeuristic AB AI (O) chose: {move}")
    print(f"Nodes expanded: {ai.nodes_expanded}")
    
    state.apply_move(move)
    print("\nAfter AI move:")
    state.pretty_print()
