from __future__ import annotations
from math import inf
from typing import Tuple, List
import random

from core.game_state import GameState, Move
from ai.base_ai import BaseAI


class AlphaBetaAI(BaseAI):
    """
    Tic Tac Toe Arena için Alpha-Beta Pruning AI.
    
    Pure Minimax ile aynı sonucu verir ama alpha-beta pruning sayesinde
    çok daha az düğüm gezilir (performans optimizasyonu).
    
    Özellikler:
    - Alpha-beta pruning ile dal budama
    - Heuristic YOK - terminal skorları Minimax ile aynı
    - Move ordering: center > corners > edges (pruning verimliliği için)
    
    Not:
    - HeuristicAlphaBetaAI'dan farkı: Non-terminal state'lerde heuristic
      evaluation kullanmaz, sadece depth limit'te 0 döner.
    """

    def __init__(self, symbol: str, max_depth: int = 999) -> None:
        super().__init__(symbol)
        self.max_depth: int = max_depth

    def choose_move(self, state: GameState) -> Move:
        """
        Verilen GameState için en iyi hamleyi alpha-beta pruning ile seçer.
        """
        if state.current_player != self.symbol:
            raise ValueError(
                f"AlphaBetaAI ({self.symbol}) called when it is {state.current_player}'s turn."
            )

        self.nodes_expanded = 0
        best_score = -inf
        best_moves: List[Move] = []

        legal_moves = state.get_legal_moves()
        if not legal_moves:
            raise ValueError("No legal moves available for AlphaBetaAI.")

        # Move ordering: daha iyi sıralama ile daha fazla pruning
        legal_moves = self._order_moves(legal_moves)

        alpha = -inf
        beta = inf

        for move in legal_moves:
            # Bu hamleyi simüle eden yeni bir state oluştur
            next_state = state.clone()
            next_state.apply_move(move)

            # Alpha-beta search
            score = self._alpha_beta(
                state=next_state,
                depth=self.max_depth - 1,
                alpha=alpha,
                beta=beta,
                maximizing_player=(next_state.current_player == self.symbol),
            )

            # Alpha'da kesilen bir dalın puanı üst sınır olabilir.
            # Eşit hamleleri seçime katmadan önce kesin puanı hesapla.
            if best_moves and score == best_score:
                score = self._alpha_beta(
                    state=next_state,
                    depth=self.max_depth - 1,
                    alpha=-inf,
                    beta=inf,
                    maximizing_player=(next_state.current_player == self.symbol),
                )

            # En iyi skoru ve hamleleri güncelle
            if score > best_score:
                best_score = score
                best_moves = [move]
            elif score == best_score:
                best_moves.append(move)

            # Root level'da alpha güncelle
            alpha = max(alpha, best_score)

        # Aynı skora sahip birden fazla hamle varsa, rastgele seç
        chosen_move = random.choice(best_moves)
        # print(f"[AlphaBeta] Best score: {best_score}, chosen move: {chosen_move}, nodes: {self.nodes_expanded}")
        return chosen_move

    def _alpha_beta(
        self,
        state: GameState,
        depth: int,
        alpha: float,
        beta: float,
        maximizing_player: bool,
    ) -> float:
        """Alpha-beta pruning ile minimax search."""
        self.nodes_expanded += 1

        # Terminal durum kontrolü
        winner = state.check_winner()
        if winner is not None:
            # Erken galibiyeti ve kaçınılmazsa geç mağlubiyeti tercih et.
            terminal_score = 1 + max(depth, 0)
            return terminal_score if winner == self.symbol else -terminal_score

        # Draw durumu (tahta dolu)
        if state.is_terminal():
            return 0.0

        # Derinlik sınırına geldiysek, neutral değerlendirme
        # (Pure Alpha-Beta - heuristic yok)
        if depth <= 0:
            return 0.0

        legal_moves = state.get_legal_moves()
        if not legal_moves:
            return 0.0

        # Move ordering: pruning verimliliği için
        legal_moves = self._order_moves(legal_moves)

        if maximizing_player:
            value = -inf
            for move in legal_moves:
                next_state = state.clone()
                next_state.apply_move(move)
                
                score = self._alpha_beta(
                    state=next_state,
                    depth=depth - 1,
                    alpha=alpha,
                    beta=beta,
                    maximizing_player=(next_state.current_player == self.symbol),
                )
                
                value = max(value, score)
                alpha = max(alpha, value)
                
                # Beta cutoff (pruning)
                if alpha >= beta:
                    break
            
            return value
        else:
            value = inf
            for move in legal_moves:
                next_state = state.clone()
                next_state.apply_move(move)
                
                score = self._alpha_beta(
                    state=next_state,
                    depth=depth - 1,
                    alpha=alpha,
                    beta=beta,
                    maximizing_player=(next_state.current_player == self.symbol),
                )
                
                value = min(value, score)
                beta = min(beta, value)
                
                # Alpha cutoff (pruning)
                if alpha >= beta:
                    break
            
            return value

    def _order_moves(self, moves: List[Move]) -> List[Move]:
        """
        Move ordering: center > corners > edges.
        
        İyi move ordering, alpha-beta pruning'in verimliliğini artırır.
        Daha iyi hamleleri önce denerek daha fazla dal budanır.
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
    
    # Boş bir oyun, X'in sırası, O = AI
    state = GameState.new_game(start_player="X")
    
    # Pure Minimax ile karşılaştırma için
    from ai.minimax_ai import MinimaxAI
    
    print("=" * 50)
    print("Alpha-Beta vs Pure Minimax Karşılaştırması")
    print("=" * 50)
    
    # X bir hamle yapsın
    state.apply_move((0, 0))
    print("\nX played (0,0):")
    state.pretty_print()
    
    # Alpha-Beta AI
    ab_ai = AlphaBetaAI(symbol="O", max_depth=9)
    ab_move = ab_ai.choose_move(state)
    ab_nodes = ab_ai.nodes_expanded
    
    # Pure Minimax AI (karşılaştırma için)
    minimax_ai = MinimaxAI(symbol="O", max_depth=9)
    minimax_move = minimax_ai.choose_move(state)
    minimax_nodes = minimax_ai.nodes_expanded
    
    print(f"\n{'Algoritma':<20} {'Hamle':<15} {'Node Sayısı':<15} {'Optimizasyon'}")
    print("-" * 70)
    print(f"{'Alpha-Beta':<20} {str(ab_move):<15} {ab_nodes:<15} {'-'}")
    print(f"{'Pure Minimax':<20} {str(minimax_move):<15} {minimax_nodes:<15} {'-'}")
    
    reduction = ((minimax_nodes - ab_nodes) / minimax_nodes * 100)
    print(f"\n✨ Alpha-Beta Pruning ile %{reduction:.1f} daha az düğüm gezildi!")
    print(f"📊 Aynı hamleyi seçtiler mi? {ab_move == minimax_move}")
