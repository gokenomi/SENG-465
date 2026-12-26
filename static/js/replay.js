const replayDialog = byId('replayDialog');
const moveList = byId('moveList');
const previousMove = byId('previousMove');
const nextMove = byId('nextMove');
const replayCells = byId('replayBoard').querySelectorAll('.cell');

function openReplay(record) {
    const { number, values, frames } = record;
    const legacy = usesOldRules(record);
    byId('legacyNotice').hidden = !legacy;
    byId('replayBoard').hidden = legacy;
    byId('replayTitle').textContent = `Match #${number} · ${values[4]}`;
    const players = byId('replayPlayers');
    players.replaceChildren();
    for (const [symbol, name] of [['X', values[0]], ['O', values[2]]]) {
        const label = document.createElement('div');
        label.textContent = `${symbol} · ${name}`;
        players.append(label);
    }

    let current = 0;
    function showMove(index) {
        const frame = frames[index];
        const [row, column] = frame.move;
        if (!legacy) renderCells(replayCells, frame);
        replayCells.forEach((cell, position) => {
            cell.classList.toggle('last-move', position === row * 3 + column);
        });
        moveList.children[current].removeAttribute('aria-current');
        current = index;
        const selected = moveList.children[index];
        selected.setAttribute('aria-current', 'step');
        selected.scrollIntoView({ block: 'nearest' });
        byId('replayCount').textContent = `Move ${index + 1} / ${frames.length}`;
        previousMove.disabled = index === 0;
        nextMove.disabled = index === frames.length - 1;
    }

    moveList.replaceChildren();
    frames.forEach(({ player, move, elapsed }, index) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = `${index + 1}. ${player} · Row ${move[0] + 1}, col ${move[1] + 1}`;
        const time = document.createElement('span');
        time.textContent = `${elapsed} ms`;
        button.append(time);
        button.addEventListener('click', () => showMove(index));
        moveList.append(button);
    });
    previousMove.onclick = () => showMove(current - 1);
    nextMove.onclick = () => showMove(current + 1);
    replayDialog.showModal();
    showMove(0);
}
