import unittest

from core.game_state import GameState


class MarkLimitTests(unittest.TestCase):
    def test_fourth_mark_removes_own_oldest_before_checking_winner(self):
        for starter in ('X', 'O'):
            with self.subTest(starter=starter):
                state = GameState.new_game(start_player=starter)
                opponent = 'O' if starter == 'X' else 'X'
                for move in [(0, 0), (1, 1), (0, 1), (2, 2), (2, 0), (1, 0)]:
                    state.apply_move(move)

                # The top row only looks complete if the expired mark is counted.
                state.apply_move((0, 2))
                self.assertIsNone(state.check_winner())
                self.assertIsNone(state.board[0][0])
                self.assertEqual(state.board[1][1], opponent)
                self.assertEqual(state.board[0][2], starter)

                state.apply_move((0, 0))
                self.assertIsNone(state.board[1][1])
                self.assertEqual(state.board[0][0], opponent)
                self.assertEqual(len(state.moves_x), 3)
                self.assertEqual(len(state.moves_o), 3)

    def test_winning_move_also_expires_a_mark(self):
        state = GameState.new_game()
        for move in [(1, 0), (0, 1), (0, 0), (2, 0), (2, 2), (1, 2), (1, 1)]:
            state.apply_move(move)
        self.assertEqual(state.check_winner(), 'X')
        self.assertIsNone(state.board[1][0])
        self.assertEqual(state.moves_x, [(0, 0), (2, 2), (1, 1)])
        self.assertEqual(state.moves_o, [(0, 1), (2, 0), (1, 2)])
