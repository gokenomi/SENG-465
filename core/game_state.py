from __future__ import annotations
from typing import List, Optional, Tuple

# Tip tanımı: bir hamle = (row, col)
Move = Tuple[int, int]

# 3x3 tahtada kazandıran tüm çizgiler
WIN_LINES: List[List[Move]] = [
    # Satırlar
    [(0, 0), (0, 1), (0, 2)],
    [(1, 0), (1, 1), (1, 2)],
    [(2, 0), (2, 1), (2, 2)],
    # Sütunlar
    [(0, 0), (1, 0), (2, 0)],
    [(0, 1), (1, 1), (2, 1)],
    [(0, 2), (1, 2), (2, 2)],
    # Çaprazlar
    [(0, 0), (1, 1), (2, 2)],
    [(0, 2), (1, 1), (2, 0)],
]


class GameState:
    """
    Tic Tac Toe Arena oyun durumunu temsil eder.

    - board: 3x3 liste, her hücre 'X', 'O' veya None
    - current_player: sıradaki oyuncu ('X' veya 'O')
    - moves_x / moves_o: her oyuncunun oynadığı hamleleri FIFO şeklinde tutan kuyruklar
    - move_count: toplam oynanan hamle sayısı
    """

    def __init__(
        self,
        board: Optional[List[List[Optional[str]]]] = None,
        current_player: str = "X",
        moves_x: Optional[List[Move]] = None,
        moves_o: Optional[List[Move]] = None,
        move_count: int = 0,
    ) -> None:
        if board is None:
            board = [[None for _ in range(3)] for _ in range(3)]

        self.board: List[List[Optional[str]]] = board
        self.current_player: str = current_player
        self.moves_x: List[Move] = moves_x if moves_x is not None else []
        self.moves_o: List[Move] = moves_o if moves_o is not None else []
        self.move_count: int = move_count

    # --------- Yardımcı factory metodu ---------
    @staticmethod
    def new_game(start_player: str = "X") -> "GameState":
        """Boş tahtayla yeni bir oyun başlatır."""
        return GameState(current_player=start_player)

    # --------- Kopya oluşturma (Minimax için önemli) ---------
    def clone(self) -> "GameState":
        """Bu GameState'in derin kopyasını döner."""
        new_board = [row[:] for row in self.board]
        new_moves_x = self.moves_x[:]
        new_moves_o = self.moves_o[:]
        return GameState(
            board=new_board,
            current_player=self.current_player,
            moves_x=new_moves_x,
            moves_o=new_moves_o,
            move_count=self.move_count,
        )

    # --------- Temel oyun fonksiyonları ---------
    def get_legal_moves(self) -> List[Move]:
        """Boş olan hücreleri döner."""
        moves: List[Move] = []
        for r in range(3):
            for c in range(3):
                if self.board[r][c] is None:
                    moves.append((r, c))
        return moves

    def check_winner(self) -> Optional[str]:
        """
        Kazanan var mı kontrol eder.
        'X' veya 'O' döner, kazanan yoksa None döner.
        (Draw tespiti şu an burada yapılmıyor.)
        """
        for line in WIN_LINES:
            symbols = [self.board[r][c] for (r, c) in line]
            if symbols[0] is not None and symbols.count(symbols[0]) == 3:
                return symbols[0]
        return None

    def get_winning_line(self) -> Optional[List[Move]]:
        """
        Kazanan çizgiyi döner (3 hücrenin koordinatları).
        Kazanan yoksa None döner.
        UI'da kazanan çizgiyi highlight etmek için kullanılır.
        """
        for line in WIN_LINES:
            symbols = [self.board[r][c] for (r, c) in line]
            if symbols[0] is not None and symbols.count(symbols[0]) == 3:
                return line
        return None

    def is_terminal(self) -> bool:
        """
        Oyun bitmiş mi?
        Şimdilik: biri kazandıysa True.
        (İleride uzun oyunlar için 'max turn' ile beraber draw da ekleyebiliriz.)
        """
        if self.check_winner() is not None:
            return True

        # Klasik oyun mantığına göre:
        # Eğer hiç boş hücre yoksa ve kazanan yoksa "draw" deriz.
        # Taş silme kuralıyla tahtanın dolması zor ama
        # yine de ekstra güvenlik için ekliyoruz.
        if all(self.board[r][c] is not None for r in range(3) for c in range(3)):
            return True

        return False

    # --------- En eski taşı silme kuralı ---------
    def _remove_oldest_opponent_mark(self) -> None:
        """
        En eski taşı silme kuralı:

        - 7. hamleden (move_count >= 7) itibaren,
        - Bir oyuncu hamlesini yaptıktan sonra (ve oyun bitmemişse),
          rakibin en eski taşı (queue'deki ilk hamle) tahtadan silinir.
        """
        # İlk altı hamlede taş silinmez
        if self.move_count < 7:
            return

        # current_player = bu hamleyi oynayan oyuncu
        opponent = "O" if self.current_player == "X" else "X"

        if opponent == "X":
            queue = self.moves_x
        else:
            queue = self.moves_o

        # Rakibin taşı varsa, en eskisini sil
        if queue:
            oldest_row, oldest_col = queue.pop(0)
            self.board[oldest_row][oldest_col] = None

    def apply_move(self, move: Move) -> "GameState":
        """
        Verilen hamleyi oynar ve yeni GameState döner.
        (Bu metot state'i MUTABLE olarak değiştiriyor gibi görünüyor ama
        Minimax için istersen clone() + apply_move() da kullanabiliriz.)
        """
        row, col = move

        if self.board[row][col] is not None:
            raise ValueError(f"Cell ({row}, {col}) is already occupied.")

        # Tahtaya taşı yerleştir
        symbol = self.current_player
        self.board[row][col] = symbol

        # Kuyruğa ekle
        if symbol == "X":
            self.moves_x.append((row, col))
        else:
            self.moves_o.append((row, col))

        self.move_count += 1

        # Önce bu hamle oyunu bitirdi mi diye bak
        winner = self.check_winner()
        if winner is None:
            # En eski taşı silme kuralını uygula (oyun bitmediyse)
            self._remove_oldest_opponent_mark()

        # Sıradaki oyuncuyu değiştir
        self.current_player = "O" if self.current_player == "X" else "X"

        return self

    # --------- Debug için basit yazdırma ---------
    def pretty_print(self) -> None:
        """Tahtayı terminalde okunaklı şekilde yazdırır."""
        symbols = {None: " ", "X": "X", "O": "O"}
        print("---------")
        for r in range(3):
            row_str = "|".join(symbols[self.board[r][c]] for c in range(3))
            print(" " + row_str)
            if r < 2:
                print("-----")
        print("---------")


# Küçük bir test: en eski taşı silme kuralı çalışıyor mu?
if __name__ == "__main__":
    state = GameState.new_game()

    # Hamle dizisi: X, O, X, O, X, O, X, O
    moves = [
        (0, 0),  # X1
        (1, 1),  # O1
        (0, 1),  # X2
        (2, 2),  # O2
        (2, 0),  # X3
        (1, 0),  # O3
        (1, 2),  # X4 -> 7. hamle, O'nun en eski taşı silinmeli
        (2, 1),  # O4 -> 8. hamle
    ]


    for m in moves:
        print(f"\nCurrent player: {state.current_player}, move: {m}")
        state.apply_move(m)
        state.pretty_print()
        print("X queue:", state.moves_x)
        print("O queue:", state.moves_o)
