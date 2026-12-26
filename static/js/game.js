const byId = id => document.getElementById(id);
const cells = Array.from(byId('board').children);
const form = byId('matchForm');
const opponent = byId('opponent');
const matchStatus = byId('matchStatus');
const matchStats = byId('matchStats');
const retryAi = byId('retryAi');
const competitors = Array.from(byId('ai1Select').options, option => ({
    key: option.value,
    name: option.textContent
}));

let humanMode = true;
let matchId = 0;
let liveMatchController = null;
let busy = false;
let history = [];
let state = null;
const historyKey = 'tic-tac-toe-arena.battle-history';
let battleHistory = [];
try {
    const legacyHistoryKey = 'finite-memory-tictactoe.battle-history';
    const currentHistory = localStorage.getItem(historyKey);
    const previousHistory = currentHistory === null ? localStorage.getItem(legacyHistoryKey) : null;
    const savedHistory = JSON.parse(currentHistory ?? previousHistory);
    if (Array.isArray(savedHistory)) {
        const records = savedHistory.filter(record =>
            Array.isArray(record) ? record.length === 6
                : Number.isSafeInteger(record?.number) && record.values?.length === 6);
        battleHistory = records.map((record, index) => Array.isArray(record)
            ? { number: records.length - index, playedAt: null, values: record }
            : record);
        if (previousHistory !== null || records.some(Array.isArray)) {
            localStorage.setItem(historyKey, JSON.stringify(battleHistory));
            if (previousHistory !== null) localStorage.removeItem(legacyHistoryKey);
        }
    }
} catch {
    // History remains available for this page if browser storage is unavailable.
}

function expiringMarks(position) {
    if (!position || position.is_terminal) return [];
    return [position.moves_x, position.moves_o]
        .filter(moves => moves.length === 3)
        .map(moves => moves[0]);
}

function usesOldRules(record) {
    const seventh = record.frames?.[6];
    return seventh?.moves_x.length > 3 || seventh?.moves_o.length > 3;
}

function renderCells(boardCells, position, playable = false) {
    const expiring = expiringMarks(position);

    boardCells.forEach((cell, index) => {
        const row = Math.floor(index / 3);
        const column = index % 3;
        const symbol = position?.board[row][column] ?? '';
        const willExpire = expiring.some(([r, c]) => r === row && c === column);
        cell.textContent = symbol;
        cell.dataset.symbol = symbol;
        cell.disabled = !playable || Boolean(symbol) || Boolean(position?.is_terminal);
        cell.classList.toggle('winning', Boolean(position?.winning_line?.some(([r, c]) => r === row && c === column)));
        cell.classList.toggle('expiring', willExpire);
        cell.setAttribute('aria-label',
            `Row ${row + 1}, column ${column + 1}, ${symbol || 'empty'}${willExpire ? `, expires on ${symbol}’s next move` : ''}`);
    });
}

function renderBoard() {
    renderCells(cells, state, humanMode && !busy && state?.current_player !== 'O');
    byId('moveCount').textContent = state?.move_count ?? 0;
    opponent.disabled = busy || (humanMode && (state?.current_player === 'O' && !state.is_terminal));
    byId('startMatch').disabled = busy;
    byId('ai1Select').disabled = busy;
    byId('ai2Select').disabled = busy;
}

function resetMatch() {
    liveMatchController?.abort();
    liveMatchController = null;
    matchId += 1;
    history = [];
    state = null;
    busy = false;
    matchStats.hidden = true;
    retryAi.hidden = true;
    byId('xStats').textContent = '';
    byId('oStats').textContent = '';
    matchStatus.textContent = humanMode ? 'Your turn' : 'Ready';
    renderBoard();
}

function switchMode(mode) {
    if (byId(mode).getAttribute('aria-pressed') === 'true') return;
    humanMode = mode === 'humanMode';
    for (const id of ['humanMode', 'battleMode', 'arenaMode']) {
        byId(id).setAttribute('aria-pressed', id === mode);
    }
    byId('arena').hidden = mode !== 'arenaMode';
    byId('singleGame').hidden = mode === 'arenaMode';
    byId('humanControls').hidden = !humanMode;
    form.hidden = mode !== 'battleMode';
    byId('battleHistory').hidden = mode !== 'battleMode';
    resetMatch();
}

function renderBattleHistory() {
    byId('emptyHistory').hidden = battleHistory.length > 0;
    byId('historyTable').hidden = battleHistory.length === 0;
    renderResults('historyTable', battleHistory.slice(0, 50));
}

function renderResults(tableId, records) {
    const formatter = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'medium' });
    const rows = records.map(record => {
        const { number, playedAt, values } = record;
        const row = document.createElement('tr');
        row.insertCell().textContent = number;
        const timeCell = row.insertCell();
        if (playedAt) {
            const time = document.createElement('time');
            time.dateTime = playedAt;
            time.textContent = formatter.format(new Date(playedAt));
            timeCell.append(time);
        } else {
            timeCell.textContent = '—';
        }
        for (const value of values) row.insertCell().textContent = value;
        if (record.frames?.length) {
            const review = document.createElement('button');
            review.type = 'button';
            review.className = 'review-moves';
            review.textContent = `View ${record.frames.length}`;
            review.setAttribute('aria-label', `View ${record.frames.length} moves for match ${number}`);
            review.addEventListener('click', () => openReplay(record));
            row.lastElementChild.replaceChildren(review);
        }
        return row;
    });
    byId(tableId).querySelector('tbody').replaceChildren(...rows);
}

function saveBattle(match, playedAt, arenaRound = null) {
    const record = {
        number: (battleHistory[0]?.number ?? 0) + 1,
        playedAt,
        arenaRound,
        frames: match.replay.map((frame, index) => {
            const { move, player, execution_time_ms } = match.moves_history[index];
            return {
                board: frame.board, current_player: frame.current_player,
                moves_x: frame.moves_x, moves_o: frame.moves_o, move_count: frame.move_count,
                winning_line: frame.winning_line, is_terminal: frame.is_terminal,
                move, player, elapsed: execution_time_ms
            };
        }),
        values: [
            match.ai1.name, match.ai1.stats.avg_time_ms,
            match.ai2.name, match.ai2.stats.avg_time_ms,
            match.winner ? `${match.winner} wins` : 'Draw',
            match.total_moves
        ]
    };
    battleHistory.unshift(record);
    // Keep complete tournaments even when older matches leave the recent history.
    battleHistory = battleHistory.filter((item, index) => index < 50 || item.arenaRound);
    try {
        localStorage.setItem(historyKey, JSON.stringify(battleHistory));
    } catch {
        byId('historyWarning').hidden = false;
    }
    renderBattleHistory();
    return record;
}

function summarizePlayer(player, symbol, moves) {
    const turns = moves.filter(turn => turn.player === symbol);
    const sum = key => turns.reduce((total, turn) => total + turn[key], 0);
    const stats = {
        avg_time_ms: Number((sum('execution_time_ms') / turns.length).toFixed(2)),
        total_nodes: sum('nodes_expanded')
    };
    if (turns[0]?.iterations !== undefined) {
        stats.total_iterations = sum('iterations');
        stats.total_rollouts = sum('rollouts');
    }
    return { name: player.name, symbol, stats };
}

async function playLiveMatch(players, status, onMove, signal) {
    const moves = [];
    const replay = [];
    let symbol = 'X';
    while (true) {
        signal?.throwIfAborted();
        const player = players[symbol === 'X' ? 0 : 1];
        status.textContent = `${symbol} · ${player.name} is thinking…`;
        const turn = await requestJson('/api/ai_turn', {
            algorithm: player.key,
            history: moves.map(stat => stat.move)
        }, signal);
        signal?.throwIfAborted();
        const frame = turn.state;
        moves.push(turn.stat);
        replay.push(frame);
        onMove(frame);
        if (frame.is_terminal) {
            return {
                winner: frame.winner,
                total_moves: frame.move_count,
                ai1: summarizePlayer(players[0], 'X', moves),
                ai2: summarizePlayer(players[1], 'O', moves),
                moves_history: moves,
                replay
            };
        }
        status.textContent = `${symbol} · ${player.name} · ${turn.stat.execution_time_ms} ms`;
        symbol = frame.current_player;
        await waitForMove(frame);
    }
}

function waitForMove(position) {
    // Silik taşların yerini takip edebilmek için biraz daha süre bırak.
    return new Promise(resolve => setTimeout(resolve, expiringMarks(position).length ? 850 : 300));
}

function showResult() {
    matchStatus.textContent = state.winner ? `${state.winner} wins` : 'Draw';
}

function searchText(stats, totals = false) {
    if (totals) {
        return stats.total_iterations === undefined
            ? `${stats.total_nodes} nodes`
            : `${stats.total_iterations} iterations, ${stats.total_rollouts} rollouts`;
    }
    return stats.iterations === undefined
        ? `${stats.nodes} nodes`
        : `${stats.iterations} iterations, ${stats.rollouts} rollouts`;
}

async function playCell(index) {
    if (cells[index].disabled) return;

    const id = matchId;
    const move = [Math.floor(index / 3), index % 3];
    const moves = [...history, move];
    busy = true;
    matchStatus.textContent = 'Playing your move…';
    renderBoard();

    try {
        const turn = await requestJson('/api/human_turn', {
            algorithm: opponent.value, history: moves, preview: true
        });
        if (id !== matchId) return;
        history = moves;
        state = turn.state;
        if (state.is_terminal) {
            showResult();
            return;
        }
        if (expiringMarks(state).length) {
            renderBoard();
            await waitForMove(state);
            if (id !== matchId) return;
        }
        await playAi(id);
    } catch (error) {
        if (id === matchId) matchStatus.textContent = error.message;
    } finally {
        if (id === matchId) {
            busy = false;
            renderBoard();
        }
    }
}

async function playAi(id) {
    busy = true;
    retryAi.hidden = true;
    matchStatus.textContent = 'AI is thinking…';
    renderBoard();

    try {
        const turn = await requestJson('/api/human_turn', { algorithm: opponent.value, history });
        if (id !== matchId) return;
        if (!turn.ai_move || turn.state.current_player !== 'X' || turn.state.move_count !== history.length + 1) {
            throw new Error('The AI did not return a valid turn.');
        }
        history = [...history, turn.ai_move];
        state = turn.state;
        if (turn.stats) {
            const { elapsed_ms, fallback } = turn.stats;
            byId('statsTitle').textContent = 'Last AI move';
            byId('oStats').textContent = `${elapsed_ms} ms · ${searchText(turn.stats)}${fallback ? ' · fallback move' : ''}`;
            matchStats.hidden = false;
        }
        if (state.is_terminal) showResult();
        else matchStatus.textContent = 'Your turn';
    } catch (error) {
        if (id === matchId) {
            matchStatus.textContent = `${error.message} Retry the AI move.`;
            retryAi.hidden = false;
        }
    } finally {
        if (id === matchId) {
            busy = false;
            renderBoard();
        }
    }
}

form.addEventListener('submit', async event => {
    event.preventDefault();
    if (busy || humanMode) return;

    resetMatch();
    const id = matchId;
    const playedAt = new Date().toISOString();
    busy = true;
    liveMatchController = new AbortController();
    const players = ['ai1Select', 'ai2Select'].map(id =>
        competitors.find(player => player.key === byId(id).value)
    );
    renderBoard();

    try {
        const match = await playLiveMatch(players, matchStatus, frame => {
            state = frame;
            renderBoard();
        }, liveMatchController.signal);
        if (id !== matchId) return;
        for (const [element, player] of [['xStats', match.ai1], ['oStats', match.ai2]]) {
            const { name, symbol, stats } = player;
            byId(element).textContent =
                `${symbol} · ${name} · ${stats.avg_time_ms} ms/move · ${searchText(stats, true)}`;
        }
        byId('statsTitle').textContent = 'Match statistics';
        matchStats.hidden = false;
        showResult();
        saveBattle(match, playedAt);
    } catch (error) {
        if (id === matchId) matchStatus.textContent = error.message;
    } finally {
        if (id === matchId) {
            liveMatchController = null;
            busy = false;
            renderBoard();
        }
    }
});

cells.forEach((cell, index) => cell.addEventListener('click', () => playCell(index)));
for (const id of ['humanMode', 'battleMode', 'arenaMode']) {
    byId(id).addEventListener('click', () => switchMode(id));
}
byId('newGame').addEventListener('click', resetMatch);
retryAi.addEventListener('click', () => playAi(matchId));
opponent.addEventListener('change', resetMatch);
renderBoard();
renderBattleHistory();
