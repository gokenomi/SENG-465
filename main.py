"""Tic Tac Toe Arena web app. Run with python main.py."""

import random
import time

from flask import Flask, jsonify, render_template, request

from core.game_state import GameState
from ai.minimax_ai import MinimaxAI
from ai.alphabeta_ai import AlphaBetaAI
from ai.heuristic_ab_ai import HeuristicAlphaBetaAI
from ai.mcts_ai import MCTSAI

app = Flask(__name__)


# Algoritma listesi - class referansları ayrı tutulur (JSON serialize edilemez)
ALGORITHM_CLASSES = {
    "minimax": MinimaxAI,
    "alphabeta": AlphaBetaAI,
    "heuristic_ab": HeuristicAlphaBetaAI,
    "mcts": MCTSAI,
}

ALGORITHMS = {
    "minimax": {
        "name": "Pure Minimax",
        "implemented": True,
        "description": "Full tree search - Optimal but slowest",
        "default_depth": 9,  # Balanced: optimal but tractable
    },
    "alphabeta": {
        "name": "Alpha-Beta Pruning",
        "implemented": True,
        "description": "Pruned search - Optimal and 3-5x faster",
        "default_depth": 9,  # Can go deeper thanks to pruning
    },
    "heuristic_ab": {
        "name": "Heuristic Alpha-Beta",
        "implemented": True,
        "description": "Heuristic evaluation - Very fast, ~85-90% accuracy",
        "default_depth": 6,  # Shallow but very fast with heuristics
    },
    "mcts": {
        "name": "Monte Carlo Tree Search",
        "implemented": True,
        "description": "Stochastic search - Flexible, time-bounded",
        "default_time_ms": 300,  # Time budget comparable to depth-based search
    },
}


def serialize_game_state(state: GameState):
    """GameState'i JSON'a çevir"""
    return {
        "board": state.board,
        "current_player": state.current_player,
        "moves_x": state.moves_x,
        "moves_o": state.moves_o,
        "move_count": state.move_count,
        "winner": state.check_winner(),
        "is_terminal": state.is_terminal(),
        "winning_line": state.get_winning_line(),
        "legal_moves": state.get_legal_moves(),
    }


@app.route('/')
def index():
    """Ana sayfa"""
    return render_template('index.html', algorithms=ALGORITHMS)


@app.route('/api/algorithms', methods=['GET'])
def get_algorithms():
    """Algoritma listesini döndür"""
    return jsonify(ALGORITHMS)


def create_ai(key, symbol, params=None):
    config = ALGORITHMS[key]
    ai_class = ALGORITHM_CLASSES[key]
    params = params or {}
    if key in ('minimax', 'alphabeta'):
        return ai_class(symbol=symbol, max_depth=params.get('max_depth', config['default_depth']))
    if key == 'heuristic_ab':
        return ai_class(symbol=symbol, depth_limit=params.get('depth_limit', config['default_depth']))
    return ai_class(symbol=symbol, time_limit_ms=params.get('time_limit_ms', config['default_time_ms']),
                    uct_c=params.get('uct_constant', 1.4))


@app.route('/api/human_turn', methods=['POST'])
def human_turn():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error='Invalid turn request.'), 400

    key = data.get('algorithm')
    history = data.get('history')
    if not isinstance(key, str) or key not in ALGORITHM_CLASSES or not isinstance(history, list):
        return jsonify(error='Invalid algorithm or move history.'), 400
    if not history or len(history) % 2 != 1:
        return jsonify(error='Expected an X move.'), 400

    state = GameState.new_game()
    for cell in history:
        if (not isinstance(cell, list) or len(cell) != 2
                or any(type(coordinate) is not int for coordinate in cell)
                or state.is_terminal() or tuple(cell) not in state.get_legal_moves()):
            return jsonify(error='Illegal move.'), 400
        state.apply_move(tuple(cell))

    if state.is_terminal() or data.get('preview') is True:
        return jsonify(state=serialize_game_state(state), ai_move=None)

    ai = create_ai(key, 'O')
    started = time.perf_counter()
    legal_moves = state.get_legal_moves()
    fallback = False
    try:
        move = ai.choose_move(state.clone())
        if move not in legal_moves:
            raise ValueError(f'AI returned an illegal move: {move!r}')
    except Exception:
        app.logger.exception('%s could not choose a move; using the original legal-move fallback', key)
        move = random.choice(legal_moves)
        fallback = True
    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    state.apply_move(move)
    stats = {'elapsed_ms': elapsed_ms, 'nodes': ai.nodes_expanded, 'fallback': fallback}
    if hasattr(ai, 'iterations'):
        stats.update(iterations=ai.iterations, rollouts=ai.rollouts)
    return jsonify(state=serialize_game_state(state), ai_move=move, stats=stats)


@app.route('/api/benchmark', methods=['POST'])
def benchmark_algorithms():
    """Tüm algoritmaları aynı oyun pozisyonunda test et"""
    data = request.json
    board = data.get('board', [[' '] * 3 for _ in range(3)])
    current_player = data.get('current_player', 'O')
    moves_x = data.get('moves_x', [])
    moves_o = data.get('moves_o', [])

    board = [
        [None if cell in (' ', '', None) else cell for cell in row]
        for row in board
    ]

    # Oyun durumunu oluştur
    state = GameState(
        board=board,
        current_player=current_player,
        moves_x=[tuple(m) for m in moves_x],
        moves_o=[tuple(m) for m in moves_o],
    )

    results = {}

    # Her algoritma için test yap (dengeli parametrelerle)
    for algo_key, algo_class in ALGORITHM_CLASSES.items():
        try:
            algo_config = ALGORITHMS[algo_key]
            
            # AI oluştur (dengeli default değerler)
            if algo_key == 'minimax':
                ai = algo_class(symbol='O', max_depth=algo_config['default_depth'])
            elif algo_key == 'alphabeta':
                ai = algo_class(symbol='O', max_depth=algo_config['default_depth'])
            elif algo_key == 'heuristic_ab':
                ai = algo_class(symbol='O', depth_limit=algo_config['default_depth'])
            elif algo_key == 'mcts':
                ai = algo_class(symbol='O', time_limit_ms=algo_config['default_time_ms'], uct_c=1.4)
            else:
                ai = algo_class(symbol='O')

            # Hamleyi hesapla ve süreyi ölç
            start_time = time.time()
            move = ai.choose_move(state)
            execution_time_ms = (time.time() - start_time) * 1000

            # İstatistikleri topla
            result = {
                'algorithm': algo_key,
                'algorithm_name': ALGORITHMS[algo_key]['name'],
                'move': move,
                'execution_time_ms': round(execution_time_ms, 2),
                'nodes_expanded': ai.nodes_expanded,
            }

            # MCTS için ek istatistikler
            if hasattr(ai, 'iterations'):
                result['iterations'] = ai.iterations
            if hasattr(ai, 'rollouts'):
                result['rollouts'] = ai.rollouts

            results[algo_key] = result

        except Exception as e:
            results[algo_key] = {
                'algorithm': algo_key,
                'algorithm_name': ALGORITHMS[algo_key]['name'],
                'error': str(e),
            }

    return jsonify(results)


@app.route('/api/ai_vs_ai', methods=['POST'])
def ai_vs_ai_game():
    """İki AI'ı birbirine karşı oynatır"""
    data = request.json
    ai1_key = data.get('ai1', 'minimax')
    ai2_key = data.get('ai2', 'alphabeta')
    game_seed = data.get('seed')
    custom_params = data.get('params', None)  # Custom parameters
    
    # Reproducibility için random seed set et
    if game_seed is not None:
        random.seed(game_seed)
    
    # AI'ları oluştur
    if ai1_key not in ALGORITHM_CLASSES or ai2_key not in ALGORITHM_CLASSES:
        return jsonify({'error': 'Invalid algorithm'}), 400
    
    params = custom_params or {}
    ai1 = create_ai(ai1_key, 'X', params.get(ai1_key))
    ai2 = create_ai(ai2_key, 'O', params.get(ai2_key))

    # Oyunu oyna
    state = GameState.new_game(start_player='X')
    moves_history = []
    ai1_stats = []
    ai2_stats = []
    
    include_replay = data.get('include_replay', False)
    replay = []
    max_moves = 100  # Sonsuz döngü önleme
    move_count = 0
    
    while not state.is_terminal() and move_count < max_moves:
        current_ai = ai1 if state.current_player == 'X' else ai2
        current_stats = ai1_stats if state.current_player == 'X' else ai2_stats
        
        # AI hamlesini hesapla
        start_time = time.time()
        move = current_ai.choose_move(state)
        execution_time_ms = (time.time() - start_time) * 1000
        
        # İstatistikleri kaydet
        stat = {
            'move': move,
            'player': state.current_player,
            'execution_time_ms': round(execution_time_ms, 2),
            'nodes_expanded': current_ai.nodes_expanded,
        }
        
        # MCTS için ek metrikler (iterations != nodes for MCTS!)
        if hasattr(current_ai, 'iterations'):
            stat['iterations'] = current_ai.iterations
        if hasattr(current_ai, 'rollouts'):
            stat['rollouts'] = current_ai.rollouts
        
        current_stats.append(stat)
        moves_history.append(stat)
        
        # Hamleyi uygula
        state.apply_move(move)
        move_count += 1
        if include_replay:
            replay.append(serialize_game_state(state.clone()))
    
    # Kazananı belirle
    winner = state.check_winner()
    winning_line = state.get_winning_line()  # Kazanan çizgisini al
    
    # Özet istatistikler
    def calc_stats(stats_list, algo_key):
        if not stats_list:
            return {}
        times = [s['execution_time_ms'] for s in stats_list]
        nodes = [s['nodes_expanded'] for s in stats_list]
        result = {
            'total_moves': len(stats_list),
            'avg_time_ms': round(sum(times) / len(times), 2),
            'total_time_ms': round(sum(times), 2),
            'avg_nodes': round(sum(nodes) / len(nodes), 2),
            'total_nodes': sum(nodes),
        }
        
        # MCTS için ek metrikler (nodes = iterations for MCTS)
        if algo_key == 'mcts':
            iterations = [s.get('iterations', 0) for s in stats_list]
            rollouts = [s.get('rollouts', 0) for s in stats_list]
            if iterations:
                result['avg_iterations'] = round(sum(iterations) / len(iterations), 2)
                result['total_iterations'] = sum(iterations)
            if rollouts:
                result['avg_rollouts'] = round(sum(rollouts) / len(rollouts), 2)
                result['total_rollouts'] = sum(rollouts)
        
        return result
    
    return jsonify({
        'winner': winner,
        'winning_line': winning_line,  # Kazanan çizgisini ekle
        'total_moves': move_count,
        'ai1': {
            'algorithm': ai1_key,
            'name': ALGORITHMS[ai1_key]['name'],
            'symbol': 'X',
            'stats': calc_stats(ai1_stats, ai1_key),
        },
        'ai2': {
            'algorithm': ai2_key,
            'name': ALGORITHMS[ai2_key]['name'],
            'symbol': 'O',
            'stats': calc_stats(ai2_stats, ai2_key),
        },
        'moves_history': moves_history,
        **({'replay': replay} if include_replay else {}),
    })


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001)
