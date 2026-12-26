import unittest
from copy import deepcopy
from unittest.mock import patch

from ai.alphabeta_ai import AlphaBetaAI
from ai.heuristic_ab_ai import HeuristicAlphaBetaAI
from ai.mcts_ai import MCTSAI
from ai.minimax_ai import MinimaxAI
from core.game_state import GameState
from main import app


ALGORITHMS = (MinimaxAI, AlphaBetaAI, HeuristicAlphaBetaAI, MCTSAI)


def position(*squares, starter="X"):
    state = GameState.new_game(starter)
    for square in squares:
        state.apply_move(divmod(square, 3))
    return state


class AlgorithmTests(unittest.TestCase):
    def test_take_win_and_block_with_expiring_marks(self):
        for symbol in ("X", "O"):
            for algorithm in ALGORITHMS:
                with self.subTest(symbol=symbol, algorithm=algorithm.__name__):
                    ai = algorithm(symbol)
                    # The first mark will expire. Only the two newest can form a line.
                    for squares, expected in [
                        ((3, 1, 0, 6, 8, 5), (1, 1)),
                        ((0, 2, 1, 6, 3, 7), (2, 2)),
                    ]:
                        state = position(*squares, starter=symbol)
                        original = deepcopy(vars(state))
                        self.assertEqual(ai.choose_move(state), expected)
                        self.assertEqual(vars(state), original)

    def test_reject_finished_games_and_wrong_turns(self):
        for algorithm in ALGORITHMS:
            with self.subTest(algorithm=algorithm.__name__):
                ai = algorithm("O")
                with self.assertRaises(ValueError):
                    ai.choose_move(position(0, 3, 1, 4, 2))
                with self.assertRaises(ValueError):
                    ai.choose_move(position())

    def test_same_board_different_expiration_order(self):
        ai = HeuristicAlphaBetaAI("X")
        expiring_center = position(4, 5, 6, 3, 7, 8)
        surviving_center = position(6, 5, 7, 3, 4, 8)
        self.assertEqual(expiring_center.board, surviving_center.board)
        self.assertGreater(ai._evaluate(surviving_center), ai._evaluate(expiring_center))

    def test_mcts_counts_expansions_and_scores_draws_at_move_limit(self):
        state = position(0, 4, 1, 8, 6, 3)
        state.move_limit = state.move_count + 1
        ai = MCTSAI("X", time_limit_ms=100)
        # Five visits to three possible children, all ending at the move limit.
        with patch("ai.mcts_ai.time.perf_counter", side_effect=[0] * 6 + [1]):
            ai.choose_move(state)
        self.assertEqual(ai.nodes_expanded, 3)
        self.assertEqual(ai.iterations, 5)
        self.assertEqual(ai.get_winrate(state), 0.5)
        win = position(3, 1, 0, 6, 8, 5)
        ai.choose_move(win)
        self.assertEqual(ai.get_winrate(win), 1)
        self.assertEqual(ai.iterations, 0)

    def test_live_match_stops_at_100_moves(self):
        cycle = (0, 1, 2, 3, 4, 5, 7, 6, 8)
        history = [divmod(cycle[i % 9], 3) for i in range(99)]
        with app.test_client() as client:
            for key in ("minimax", "alphabeta", "heuristic_ab", "mcts"):
                with self.subTest(algorithm=key):
                    data = {"algorithm": key, "history": history}
                    response = client.post("/api/ai_turn", json=data)
                    self.assertEqual(response.status_code, 200)
                    frame = response.json["state"]
                    self.assertEqual(frame["move_count"], 100)
                    self.assertTrue(frame["is_terminal"])
                    self.assertIsNone(frame["winner"])
                    self.assertEqual(frame["legal_moves"], [])
                    data["history"] = history + [response.json["stat"]["move"]]
                    self.assertEqual(client.post("/api/ai_turn", json=data).status_code, 400)
