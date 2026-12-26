const startRound = byId('startRound');
const arenaStatus = byId('arenaStatus');
const arenaBoards = byId('arenaBoards');
const roundReport = byId('roundReport');
const finishedBoards = byId('finishedBoards');
let pairings = [];
const tournamentSelect = byId('tournamentSelect');
const stageButtons = {
    semifinals: byId('semifinalsReport'),
    final: byId('finalReport')
};
let tournament = battleHistory.find(record => record.arenaRound)?.arenaRound.tournament ?? 0;

function displayReport(number, stage) {
    const records = battleHistory.filter(record => record.arenaRound?.tournament === number);
    if (!records.length) return;
    const selected = stage ?? records[0].arenaRound.stage;
    for (const [name, button] of Object.entries(stageButtons)) {
        button.disabled = !records.some(record => record.arenaRound.stage === name);
        button.setAttribute('aria-pressed', name === selected);
    }
    tournamentSelect.value = String(number);
    const matches = records.filter(record => record.arenaRound.stage === selected);
    renderResults('roundTable', matches.reverse());
    renderFinishedBoards(records);
    roundReport.hidden = false;
}

function renderFinishedBoards(records) {
    finishedBoards.replaceChildren();
    const visibleMatches = new Set(Array.from(arenaBoards.children, card => Number(card.dataset.match)));
    for (const stage of ['final', 'semifinals']) {
        const games = records.filter(record =>
            record.arenaRound.stage === stage && record.frames?.length && !visibleMatches.has(record.number)
        );
        if (!games.length) continue;
        const section = document.createElement('section');
        section.className = 'panel previous-round';
        const title = document.createElement('h3');
        title.textContent = stage === 'final' ? 'Final' : 'Semifinals';
        const boards = document.createElement('div');
        boards.className = 'board-grid';
        for (const record of games.reverse()) {
            const [x, , o, , result] = record.values;
            const card = createMatchCard([x, o]);
            card.dataset.match = record.number;
            const lastFrame = record.frames.at(-1);
            if (usesOldRules(record)) {
                card.querySelector('.board').remove();
                card.querySelector('.result').textContent = `${result} · Previous rules`;
            } else {
                renderCells(card.querySelectorAll('.cell'), lastFrame);
                card.querySelector('.result').textContent = result;
            }
            card.querySelector('.count').textContent = lastFrame.move_count;
            addReplayButton(card, record);
            boards.append(card);
        }
        section.append(title, boards);
        finishedBoards.append(section);
    }
}

function addReplayButton(card, record) {
    const replay = document.createElement('button');
    replay.className = 'secondary';
    replay.textContent = `Review match #${record.number}`;
    replay.addEventListener('click', () => openReplay(record));
    card.append(replay);
}

function refreshReports() {
    const tournaments = new Map();
    for (const { arenaRound, playedAt } of battleHistory) {
        if (arenaRound) tournaments.set(arenaRound.tournament, playedAt);
    }
    tournamentSelect.replaceChildren();
    for (const [number, started] of tournaments) {
        const date = new Date(started).toLocaleDateString();
        tournamentSelect.add(new Option(`Tournament ${number} · ${date}`, number));
    }
    displayReport(tournament);
}

for (const [stage, button] of Object.entries(stageButtons)) {
    button.addEventListener('click', () => displayReport(Number(tournamentSelect.value), stage));
}
tournamentSelect.addEventListener('change', () => displayReport(Number(tournamentSelect.value)));
refreshReports();

function drawSemifinals() {
    const shuffled = competitors.slice();
    for (let i = shuffled.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [shuffled[i], shuffled[j]] = [shuffled[j], shuffled[i]];
    }
    return [[shuffled[0], shuffled[1]], [shuffled[2], shuffled[3]]];
}

function createMatchCard(names) {
    const card = byId('arenaMatch').content.firstElementChild.cloneNode(true);
    for (const [index, name] of names.entries()) {
        const label = document.createElement('div');
        label.textContent = `${index === 0 ? 'X' : 'O'} · ${name}`;
        card.querySelector('.players').append(label);
    }
    return card;
}

function prepareBoard(pair) {
    const card = createMatchCard(pair.players.map(player => player.name));
    pair.card = card;
    pair.cells = card.querySelectorAll('.cell');
    pair.result = card.querySelector('.result');
    pair.count = card.querySelector('.count');
    renderCells(pair.cells, null);
    arenaBoards.append(card);
}

async function playArenaMatch(pair, playedAt) {
    try {
        const match = await playLiveMatch(pair.players, pair.result, frame => {
            renderCells(pair.cells, frame);
            pair.count.textContent = frame.move_count;
        });
        pair.winner = match.winner ? pair.players[match.winner === 'X' ? 0 : 1] : null;
        pair.result.textContent = pair.winner ? `${pair.winner.name} wins` : 'Draw';
        const stage = pairings.length === 2 ? 'semifinals' : 'final';
        const record = saveBattle(match, playedAt, { tournament, stage });
        pair.card.dataset.match = record.number;
        if (stage === 'semifinals' && pair.winner) addReplayButton(pair.card, record);
        if (!pair.winner) pair.players.reverse();
    } catch (error) {
        pair.winner = undefined;
        pair.result.textContent = error.message;
    }
}

function boardPositions() {
    return new Map(Array.from(document.querySelectorAll('#arena [data-match]'), card =>
        [card.dataset.match, card.getBoundingClientRect()]
    ));
}

function slideBoards(positions) {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    for (const card of finishedBoards.querySelectorAll('[data-match]')) {
        const before = positions.get(card.dataset.match);
        if (!before?.width) continue;
        const after = card.getBoundingClientRect();
        if (!after.width) continue;
        card.animate([
            { transform: `translate(${before.left - after.left}px, ${before.top - after.top}px) scale(${before.width / after.width})` },
            { transform: 'none' }
        ], { duration: 500, easing: 'cubic-bezier(.22,.8,.3,1)' });
    }
}

function showRoundReport() {
    const positions = boardPositions();
    const finalists = pairings.map(pair => pair.winner);
    const complete = finalists.every(Boolean);
    const final = pairings.length === 1;
    if (complete && !final) {
        // Keep both winning positions in place until the user starts the final.
        byId('roundTitle').textContent = 'Semifinals complete';
        startRound.textContent = 'Start Final';
        startRound.hidden = false;
        refreshReports();
        return;
    }
    arenaBoards.hidden = true;
    arenaBoards.replaceChildren();
    refreshReports();
    if (!complete) {
        const retry = pairings.some(pair => pair.winner === undefined);
        arenaStatus.textContent = retry ? 'A match failed. Retry the unfinished matches.'
            : 'Draw. The tied players will swap X and O.';
        startRound.textContent = retry ? 'Retry' : 'Start Rematch';
    } else {
        arenaStatus.textContent = `Champion · ${finalists[0].name}`;
        startRound.textContent = 'New Tournament';
    }
    startRound.hidden = false;
    slideBoards(positions);
}

startRound.addEventListener('click', async () => {
    if (startRound.hidden) return;
    const positions = boardPositions();
    byId('roster').hidden = true;
    startRound.hidden = true;
    arenaBoards.hidden = false;
    arenaBoards.replaceChildren();
    arenaStatus.textContent = '';
    if (pairings.every(pair => pair.winner)) {
        const startingFinal = pairings.length === 2;
        if (startingFinal) displayReport(tournament, 'semifinals');
        if (!startingFinal) tournament += 1;
        const groups = startingFinal ? [pairings.map(pair => pair.winner)] : drawSemifinals();
        pairings = groups.map(players => ({ players }));
    }
    byId('roundTitle').textContent = pairings.length === 2 ? 'Semifinals' : 'Final';
    const pending = pairings.filter(pair => !pair.winner);
    for (const pair of pairings) {
        if (pair.winner) arenaBoards.append(pair.card);
        else prepareBoard(pair);
    }
    if (pending.length !== pairings.length) refreshReports();
    slideBoards(positions);
    byId('arenaStage').scrollIntoView({ block: 'nearest', behavior: 'instant' });
    const playedAt = new Date().toISOString();
    await Promise.all(pending.map(pair => playArenaMatch(pair, playedAt)));
    if (pairings.length === 1 || !pairings.every(pair => pair.winner)) {
        await new Promise(resolve => setTimeout(resolve, 1200));
    }
    showRoundReport();
});
