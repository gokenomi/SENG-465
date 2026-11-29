from __future__ import annotations
from math import inf
from typing import Tuple, List
import random
import time

from core.game_state import GameState, Move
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
        self.depth_limit: int = depth_limit
        self.max_time_seconds: float = 30.0  # Safety timeout
        self.start_time: float = 0.0
    
    def choose_move(self, state: GameState) -> Move:
        """En iyi hamleyi seçer (alpha-beta pruning ile)."""
        if state.current_player != self.symbol:
            raise ValueError(
                f"HeuristicAlphaBetaAI ({self.symbol}) called when it is {state.current_player}'s turn."
            )
        
        self.nodes_expanded = 0
        self.start_time = time.time()
        
        score, move = self._alpha_beta(
            state=state,
            depth=self.depth_limit,
            alpha=-inf,
            beta=inf,
            maximizing_player=True
        )
        
        if move is None:
            # Fallback (terminal state veya legal move yok)
            legal_moves = state.get_legal_moves()
            if not legal_moves:
                raise RuntimeError("No legal moves available")
            move = random.choice(legal_moves)
        
        return move
    
    def _alpha_beta(
        self,
        state: GameState,
        depth: int,
        alpha: float,
        beta: float,
        maximizing_player: bool
    ) -> Tuple[float, Move]:
        """Alpha-beta pruning ile minimax search."""
        self.nodes_expanded += 1
        
        # Timeout kontrolü
        if time.time() - self.start_time > self.max_time_seconds:
            raise TimeoutError(f"AI search exceeded {self.max_time_seconds}s timeout")
        
        # Terminal veya depth limit kontrolü
        if state.is_terminal() or depth <= 0:
            eval_score = self._evaluate(state)
            return eval_score, None
        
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
        
        # Feature extraction
        f_win2 = f_oppwin2 = f_win1 = f_oppwin1 = 0
        
        opponent = "O" if self.symbol == "X" else "X"
        
        # Tüm çizgileri kontrol et (satırlar, sütunlar, çaprazlar)
        lines = self._get_all_lines(state)
        
        for line in lines:
            my_count = sum(1 for cell in line if cell == self.symbol)
            opp_count = sum(1 for cell in line if cell == opponent)
            empty_count = sum(1 for cell in line if cell is None)
            
            # Mixed lines (hem X hem O var) stratejik değere sahip değil
            if my_count > 0 and opp_count > 0:
                continue
            
            # 2-in-a-row (kazanma şansı)
            if my_count == 2 and empty_count == 1:
                f_win2 += 1
            elif my_count == 1 and empty_count == 2:
                f_win1 += 1
            
            # Opponent 2-in-a-row (bloke etme gerekiyor)
            if opp_count == 2 and empty_count == 1:
                f_oppwin2 += 1
            elif opp_count == 1 and empty_count == 2:
                f_oppwin1 += 1
        
        # Weights (tunable)
        w_win2 = 10
        w_oppwin2 = -12  # Savunma öncelikli
        w_win1 = 1
        w_oppwin1 = -1
        
        score = (
            w_win2 * f_win2 +
            w_oppwin2 * f_oppwin2 +
            w_win1 * f_win1 +
            w_oppwin1 * f_oppwin1 +
            self._center_corner_bonus(state)
        )
        
        return float(score)
    
    def _get_all_lines(self, state: GameState) -> List[List[str]]:
        """Tahtadaki tüm satır, sütun ve çaprazları döner."""
        board = state.board
        lines = []
        
        # Satırlar
        for r in range(3):
            lines.append([board[r][0], board[r][1], board[r][2]])
        
        # Sütunlar
        for c in range(3):
            lines.append([board[0][c], board[1][c], board[2][c]])
        
        # Çaprazlar
        lines.append([board[0][0], board[1][1], board[2][2]])
        lines.append([board[0][2], board[1][1], board[2][0]])
        
        return lines
    
    def _center_corner_bonus(self, state: GameState) -> int:
        """Center ve corner kontrolü için bonus skor."""
        board = state.board
        opponent = "O" if self.symbol == "X" else "X"
        score = 0
        
        # Center (1, 1) - en stratejik nokta
        if board[1][1] == self.symbol:
            score += 2
        elif board[1][1] == opponent:
            score -= 2
        
        # Corners
        corners = [(0, 0), (0, 2), (2, 0), (2, 2)]
        for r, c in corners:
            if board[r][c] == self.symbol:
                score += 1
            elif board[r][c] == opponent:
                score -= 1
        
        return score
    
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
