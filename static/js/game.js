const byId = id => document.getElementById(id);
const cells = Array.from(document.querySelectorAll('.cell'));
const form = byId('matchForm');
const opponent = byId('opponent');
const matchStatus = byId('matchStatus');
const matchStats = byId('matchStats');
const retryAi = byId('retryAi');

let humanMode = true;
let matchId = 0;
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

function renderBoard() {
    const opponentMoves = state?.current_player === 'X' ? state.moves_o : state?.moves_x;
    const expiring = state?.move_count >= 6 && !state.is_terminal ? opponentMoves[0] : null;

    cells.forEach((cell, index) => {
        const row = Math.floor(index / 3);
        const column = index % 3;
        const symbol = state?.board[row][column] ?? '';
        const willExpire = expiring?.[0] === row && expiring[1] === column;
        cell.textContent = symbol;
        cell.dataset.symbol = symbol;
        cell.disabled = !humanMode || busy || Boolean(symbol) || Boolean(state?.is_terminal)
            || state?.current_player === 'O';
        cell.classList.toggle('winning', Boolean(state?.winning_line?.some(([r, c]) => r === row && c === column)));
        cell.classList.toggle('expiring', willExpire);
        cell.setAttribute('aria-label',
            `Row ${row + 1}, column ${column + 1}, ${symbol || 'empty'}${willExpire ? ', oldest opponent mark' : ''}`);
    });
    byId('moveCount').textContent = state?.move_count ?? 0;
    opponent.disabled = busy || (humanMode && (state?.current_player === 'O' && !state.is_terminal));
    byId('startMatch').disabled = busy;
    byId('ai1Select').disabled = busy;
    byId('ai2Select').disabled = busy;
}

function resetMatch() {
    matchId += 1;
    history = [];
    state = null;
    busy = false;
    matchStats.hidden = true;
    retryAi.hidden = true;
    byId('xStats').textContent = '';
    byId('oStats').textContent = '';
    matchStatus.textContent = humanMode ? 'Your turn (X)' : 'Ready';
    renderBoard();
}

function switchMode(playHuman) {
    if (humanMode === playHuman) return;
    humanMode = playHuman;
    byId('humanMode').setAttribute('aria-pressed', playHuman);
    byId('battleMode').setAttribute('aria-pressed', !playHuman);
    byId('humanControls').hidden = !playHuman;
    form.hidden = playHuman;
    byId('battleHistory').hidden = playHuman;
    resetMatch();
}

function renderBattleHistory() {
    byId('emptyHistory').hidden = battleHistory.length > 0;
    byId('historyTable').hidden = battleHistory.length === 0;
    const formatter = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'medium' });
    const rows = battleHistory.map(({ number, playedAt, values }) => {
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
        return row;
    });
    byId('historyRows').replaceChildren(...rows);
}

function saveBattle(match, playedAt) {
    battleHistory.unshift({
        number: (battleHistory[0]?.number ?? 0) + 1,
        playedAt,
        values: [
            match.ai1.name, match.ai1.stats.avg_time_ms,
            match.ai2.name, match.ai2.stats.avg_time_ms,
            match.winner ? `${match.winner} wins` : 'Draw',
            match.total_moves
        ]
    });
    battleHistory = battleHistory.slice(0, 50);
    try {
        localStorage.setItem(historyKey, JSON.stringify(battleHistory));
    } catch {
        // Keep the current page's history even when storage is blocked.
    }
    renderBattleHistory();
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
        else matchStatus.textContent = 'Your turn (X)';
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
    matchStatus.textContent = 'Calculating match…';
    renderBoard();

    try {
        const match = await requestJson('/api/ai_vs_ai', {
            ai1: byId('ai1Select').value,
            ai2: byId('ai2Select').value,
            include_replay: true
        });
        if (id !== matchId) return;
        matchStatus.textContent = 'Playing moves…';
        for (const frame of match.replay) {
            await new Promise(resolve => setTimeout(resolve, 200));
            if (id !== matchId) return;
            state = frame;
            renderBoard();
        }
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
            busy = false;
            renderBoard();
        }
    }
});

cells.forEach((cell, index) => cell.addEventListener('click', () => playCell(index)));
byId('humanMode').addEventListener('click', () => switchMode(true));
byId('battleMode').addEventListener('click', () => switchMode(false));
byId('newGame').addEventListener('click', resetMatch);
retryAi.addEventListener('click', () => playAi(matchId));
opponent.addEventListener('change', resetMatch);
renderBoard();
renderBattleHistory();
