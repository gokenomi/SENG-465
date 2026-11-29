from __future__ import annotations
import math
import random
import time
from typing import List, Optional, Tuple

from core.game_state import GameState, Move
from ai.base_ai import BaseAI


class MCTSNode:
    """
    Monte Carlo Tree Search için ağaç düğümü.
    
    UCT (Upper Confidence Bound for Trees) formülü ile en iyi child seçilir:
    UCT = (wins/visits) + c * sqrt(ln(parent_visits) / visits)
    """
    
    __slots__ = (
        "game_state", "player_to_move", "parent", "move", 
        "children", "untried_moves", "visits", "wins_for_root"
    )
    
    def __init__(
        self,
        game_state: GameState,
        player_to_move: str,
        parent: Optional[MCTSNode] = None,
        move: Optional[Move] = None
    ):
        self.game_state = game_state
        self.player_to_move = player_to_move
        self.parent = parent
        self.move = move

        self.children: List[MCTSNode] = []
        self.untried_moves: List[Move] = game_state.get_legal_moves()
        self.visits: int = 0
        # Root player perspektifinden kazanma sayısı (win=1, draw=0.5, loss=0)
        self.wins_for_root: float = 0.0
    
    def is_fully_expanded(self) -> bool:
        """Tüm legal move'lar denendi mi?"""
        return len(self.untried_moves) == 0
    
    def best_child_uct(self, c: float, root_player: str) -> MCTSNode:
        """
        UCT formülü ile en iyi child'ı seç.
        c = exploration parameter (genellikle sqrt(2) veya 1.4)
        """
        if not self.children:
            raise ValueError("No children to select")
        
        ln_parent = math.log(self.visits + 1)
        best_child = None
        best_uct = -1e18
        
        for child in self.children:
            if child.visits == 0:
                # Hiç denenmemiş child'lara öncelik ver
                uct = 1e18
            else:
                # Exploitation: winrate
                exploit = child.wins_for_root / child.visits
                if self.player_to_move != root_player:
                    exploit = 1.0 - exploit
                # Exploration: sqrt(ln(N)/n)
                explore = c * math.sqrt(ln_parent / child.visits)
                uct = exploit + explore
            
            if uct > best_uct:
                best_uct = uct
                best_child = child
        
        return best_child


class MCTSAI(BaseAI):
    """
    Tic Tac Toe Arena için Monte Carlo Tree Search AI.
    
    MCTS Algoritması:
    1. Selection: UCT ile en promising node'u seç
    2. Expansion: Yeni child node ekle
    3. Simulation (Rollout): Random playout ile oyunu bitir
    4. Backpropagation: Sonucu root'a kadar yay
    
    Time-based iteration: Verilen süre dolana kadar iterasyon yapar.
    """
    
    def __init__(self, symbol: str, time_limit_ms: int = 200, uct_c: float = 1.4, rollout_max_steps: int = 60) -> None:
        super().__init__(symbol)
        self.time_limit_ms: int = time_limit_ms
        self.uct_c: float = uct_c  # UCT exploration parameter
        self.iterations: int = 0
        self.rollout_max_steps: int = rollout_max_steps
        self.rollouts: int = 0
    
    def choose_move(self, state: GameState) -> Move:
        """MCTS ile en iyi hamleyi seç."""
        if state.current_player != self.symbol:
            raise ValueError(
                f"MCTSAI ({self.symbol}) called when it is {state.current_player}'s turn."
            )
        
        self.nodes_expanded = 0
        self.iterations = 0
        self.rollouts = 0
        
        start_time = time.perf_counter()
        deadline = start_time + (self.time_limit_ms / 1000.0)
        
        # Root node oluştur
        root = MCTSNode(
            game_state=state.clone(),
            player_to_move=state.current_player,
            parent=None,
            move=None
        )
        root_player = self.symbol
        
        legal_moves = root.untried_moves
        if not legal_moves:
            raise RuntimeError("No legal moves available")

        # Önce doğrudan galibiyetleri ve rakibin tek hamlelik tehditlerini kontrol et.
        safe_moves = []
        for move in legal_moves:
            after_move = state.clone()
            after_move.apply_move(move)
            if after_move.check_winner() == root_player:
                return move
            if not self._can_win_next(after_move):
                safe_moves.append(move)
        candidates = safe_moves or legal_moves
        if len(candidates) == 1:
            return candidates[0]
        root.untried_moves = candidates.copy()

        # Time-based iterations
        while time.perf_counter() < deadline:
            node = root
            
            # 1) Selection: UCT ile en iyi node'u seç
            while (not node.game_state.is_terminal()) and node.is_fully_expanded() and node.children:
                node = node.best_child_uct(self.uct_c, root_player)
            
            # 2) Expansion: Yeni child ekle
            if (not node.game_state.is_terminal()) and node.untried_moves:
                move = random.choice(node.untried_moves)
                node.untried_moves.remove(move)
                
                child_state = node.game_state.clone()
                child_state.apply_move(move)
                
                child_player = child_state.current_player
                child = MCTSNode(
                    game_state=child_state,
                    player_to_move=child_player,
                    parent=node,
                    move=move
                )
                node.children.append(child)
                node = child
            
            # 3) Simulation (Rollout): Random playout
            winner = self._rollout(node.game_state, node.player_to_move)
            self.rollouts += 1
            
            # 4) Backpropagation: Sonucu root'a kadar yay
            self._backpropagate(node, winner, root_player)
            
            self.iterations += 1
        
        self.nodes_expanded = self.iterations
        
        # En çok ziyaret edilen child'ı seç (robust child)
        if not root.children:
            # Fallback (nadiren olur)
            return random.choice(candidates)
        
        best_child = max(root.children, key=lambda ch: ch.visits)
        return best_child.move

    @staticmethod
    def _can_win_next(state: GameState) -> bool:
        player = state.current_player
        for move in state.get_legal_moves():
            reply = state.clone()
            reply.apply_move(move)
            if reply.check_winner() == player:
                return True
        return False

    def _rollout(self, state: GameState, player_to_move: str) -> Optional[str]:
        """
        Random playout: taş silme kuralı yüzünden sonsuz döngü ihtimali var.
        Bu yüzden max step limiti koyuyoruz.
        """
        sim_state = state.clone()
        steps = 0

        while (not sim_state.is_terminal()) and (steps < self.rollout_max_steps):
            legal_moves = sim_state.get_legal_moves()
            if not legal_moves:
                break

            move = random.choice(legal_moves)
            sim_state.apply_move(move)
            steps += 1

        # Step limiti dolduysa winner yoksa None döner -> draw gibi davranır
        return sim_state.check_winner()

    def _backpropagate(self, node: MCTSNode, winner: Optional[str], root_player: str) -> None:
        """
        Sonucu root'a kadar yay.
        Reward (root player perspektifinden):
        - Win: 1.0
        - Draw: 0.5
        - Loss: 0.0
        """
        if winner is None:
            reward = 0.5  # Draw
        elif winner == root_player:
            reward = 1.0  # Win
        else:
            reward = 0.0  # Loss
        
        current = node
        while current is not None:
            current.visits += 1
            current.wins_for_root += reward
            current = current.parent
    
    def get_winrate(self, state: GameState) -> float:
        """
        Son MCTS çalıştırmasının en iyi winrate'ini döner.
        Debug/istatistik için kullanılabilir.
        """
        # Bu metot choose_move'dan sonra çağrılırsa anlamlı olur
        # Şu an için basit bir implementasyon
        return 0.0


# Test kodu
if __name__ == "__main__":
    from core.game_state import GameState
    
    state = GameState.new_game(start_player="X")
    ai = MCTSAI(symbol="O", time_limit_ms=500, uct_c=1.4)
    
    # Birkaç hamle oyna
    state.apply_move((1, 1))  # X center'a
    print("After X plays center:")
    state.pretty_print()
    
    move = ai.choose_move(state)
    print(f"\nMCTS AI (O) chose: {move}")
    print(f"Iterations: {ai.iterations}")
    print(f"Rollouts: {ai.rollouts}")
    print(f"Time limit: {ai.time_limit_ms}ms")
    
    state.apply_move(move)
    print("\nAfter AI move:")
    state.pretty_print()
