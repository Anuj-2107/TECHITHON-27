/* Progressive maze, typing, quiz and additional game modes. */
'use strict';
// Progressive games share the existing score endpoint and respect route cleanup.
const legacyGame = window.startGame;
function makeMaze(n) {
    const grid = Array.from({ length: n }, () => Array(n).fill(1)), stack = [[1, 1]];
    grid[1][1] = 0;
    while (stack.length) {
        const [x, y] = stack.at(-1), choices = [[2, 0], [-2, 0], [0, 2], [0, -2]].filter(([dx, dy]) => x + dx > 0 && x + dx < n - 1 && y + dy > 0 && y + dy < n - 1 && grid[y + dy][x + dx]);
        if (!choices.length) {
            stack.pop();
            continue;
        }
        const [dx, dy] = choices[Math.floor(Math.random() * choices.length)];
        grid[y + dy / 2][x + dx / 2] = 0;
        grid[y + dy][x + dx] = 0;
        stack.push([x + dx, y + dy]);
    }
    return grid;
}
const quizBank = [['What does CPU stand for?', ['Central Processing Unit', 'Core Program Utility', 'Control Power Unit', 'Computer Personal Unit'], 0, 1], ['Which is a database language?', ['CSS', 'SQL', 'JPEG', 'HTML'], 1, 1], ['Which number system uses only 0 and 1?', ['Decimal', 'Octal', 'Binary', 'Hexadecimal'], 2, 1], ['What does HTML describe?', ['Web page structure', 'Network routing', 'Audio compression', 'Battery capacity'], 0, 1], ['Which device measures temperature?', ['Accelerometer', 'Thermistor', 'Microphone', 'Gyroscope'], 1, 1], ['Which data structure follows FIFO?', ['Stack', 'Tree', 'Heap', 'Queue'], 3, 2], ['What is the main purpose of an index in a database?', ['Faster lookup', 'Encrypt records', 'Delete backups', 'Create a network'], 0, 2], ['Which protocol encrypts ordinary web traffic?', ['FTP', 'HTTP', 'HTTPS', 'ARP'], 2, 2], ['Which model learns from labelled examples?', ['Unsupervised learning', 'Supervised learning', 'Random search', 'Sorting'], 1, 2], ['Which traversal explores a graph level by level?', ['DFS', 'BFS', 'Merge sort', 'Binary search'], 1, 2], ['What is the time complexity of binary search on a sorted array?', ['O(n²)', 'O(n)', 'O(log n)', 'O(1)'], 2, 3], ['Which SQL property ensures a transaction is all-or-nothing?', ['Isolation', 'Durability', 'Atomicity', 'Consistency'], 2, 3], ['What problem does regularisation primarily address?', ['Overfitting', 'Slow internet', 'Missing hardware', 'Unicode encoding'], 0, 3], ['Which algorithm finds shortest paths with non-negative weights?', ['Dijkstra', 'Bubble sort', 'K-means', 'RSA'], 0, 3], ['Which mechanism reduces vanishing gradients in deep residual networks?', ['Residual connections', 'One-hot encoding', 'Packet routing', 'Data duplication'], 0, 3], ['Which expression is equivalent to NOT(A AND B)?', ['NOT A AND NOT B', 'NOT A OR NOT B', 'A OR B', 'A AND B'], 1, 3]];
const passages = ['Innovation begins with curiosity.', 'Write clear code and test every assumption.', 'A robust application handles errors gracefully and gives users useful feedback.', 'An efficient algorithm balances time complexity, memory usage, readability, and correctness.', 'Reliable systems separate authentication, data validation, persistence, and presentation into well-defined components.', 'def solve(items): return sorted(set(items))', 'SELECT event_id, COUNT(*) FROM registrations GROUP BY event_id;', 'A model is only useful when its predictions are evaluated against meaningful evidence.'];
window.startGame = function (id, stage) {
    if (!['maze', 'typing', 'quiz'].includes(id))
        return legacyGame(id, stage);
    let active = true, level = 1, clock = null, audio = null, sound = false, frame = 0;
    const storageKey = 'techithon-level-' + id;
    try {
        level = Math.max(1, Math.min(100000, parseInt(localStorage.getItem(storageKey), 10) || 1));
    }
    catch { }
    ;
    function advance() {
        level++;
        try {
            localStorage.setItem(storageKey, String(level));
        }
        catch { }
        round();
    }
    const $g = s => stage.querySelector(s);
    const tone = f => {
        if (!sound)
            return;
        try {
            audio = audio || new (window.AudioContext || window.webkitAudioContext)();
            audio.resume();
            const o = audio.createOscillator(), g = audio.createGain();
            o.frequency.value = f;
            o.connect(g);
            g.connect(audio.destination);
            g.gain.value = .035;
            o.start();
            o.stop(audio.currentTime + .12);
        }
        catch { }
    };
    const status = t => { $g('.game-meta').textContent = t; };
    const ui = (txt, body) => { stage.innerHTML = `<div class="game-banner"><div><span class="tag">ENDLESS CHALLENGE</span><h3>Level ${level}</h3></div><button id="newSound">${sound ? 'Sound on' : 'Sound off'} ♪</button></div><p>${txt}</p><div class="game-meta" role="status">Ready</div>${body}<div class="actions"><button id="restartLevel">Restart level</button></div>`; $g('#newSound').onclick = () => { sound = !sound; $g('#newSound').textContent = sound ? 'Sound on ♪' : 'Sound off ♪'; tone(620); }; $g('#restartLevel').onclick = () => { clearTimeout(clock); cancelAnimationFrame(frame); round(); }; };
    const saved = () => { saveScore(id, Math.min(500, level * 35)); tone(880); };
    let move = null, mode = 'computer', turn = 0, points = [0, 0], questionCount = 0;
    function nextButton(fn) { const b = document.createElement('button'); b.className = 'gold'; b.textContent = 'Next level →'; b.onclick = fn; stage.append(b); }
    function maze() {
        const n = Math.min(31, 7 + 2 * level), grid = makeMaze(n);
        let x = 1, y = 1, moves = 0, won = false, px = 1, py = 1;
        ui('Navigate the generated maze. Each level creates a new route with increasing complexity.', `<canvas id="mazeCanvas" width="600" height="600" aria-label="Progressive maze"></canvas><div class="game-controls"><button data-dir="0,-1">↑</button><br><button data-dir="-1,0">←</button><button data-dir="0,1">↓</button><button data-dir="1,0">→</button></div>`);
        const c = $g('canvas').getContext('2d'), z = 600 / n;
        const bg = document.createElement('canvas');
        bg.width = bg.height = 600;
        const bc = bg.getContext('2d');
        bc.fillStyle = '#0a1020';
        bc.fillRect(0, 0, 600, 600);
        grid.forEach((r, j) => r.forEach((v, i) => {
            if (v) {
                bc.fillStyle = '#27394c';
                bc.fillRect(i * z + 1, j * z + 1, z - 2, z - 2);
            }
        }));
        bc.fillStyle = '#e7c77d';
        bc.fillRect((n - 2) * z + 3, (n - 2) * z + 3, z - 6, z - 6);
        function draw() { c.drawImage(bg, 0, 0); c.fillStyle = '#81e9e2'; c.beginPath(); c.arc((px + .5) * z, (py + .5) * z, z * .34, 0, Math.PI * 2); c.fill(); }
        function animate() {
            if (!active)
                return;
            px += (x - px) * .42;
            py += (y - py) * .42;
            draw();
            if (Math.abs(px - x) + Math.abs(py - y) > .02)
                frame = requestAnimationFrame(animate);
            else {
                px = x;
                py = y;
                draw();
            }
        }
        move = (dx, dy) => {
            if (won || grid[y + dy]?.[x + dx] !== 0)
                return;
            x += dx;
            y += dy;
            moves++;
            cancelAnimationFrame(frame);
            animate();
            status(`Level ${level} · ${moves} moves`);
            if (x === n - 2 && y === n - 2) {
                won = true;
                status(`Level ${level} cleared! ${moves} moves.`);
                saved();
                nextButton(advance);
            }
        };
        stage.querySelectorAll('[data-dir]').forEach(b => b.onclick = () => move(...b.dataset.dir.split(',').map(Number)));
        draw();
    }
    function typing() {
        move = null;
        const phrase = Array.from({ length: Math.min(6, 1 + Math.floor(level / 2)) }, (_, i) => passages[(level - 1 + i) % passages.length]).join(' ');
        ui('Type the passage accurately. Reach 95% accuracy to unlock the next level. Longer passages appear as you advance.', `<div class="typing-text" id="typingTarget"></div><label>Type the passage<textarea id="progressTyping" rows="4" spellcheck="false" autocomplete="off" maxlength="${phrase.length}"></textarea></label><button id="finishTyping" class="gold">Check result</button>`);
        const input = $g('textarea');
        let started = 0, done = false;
        function draw() { const v = input.value; $g('#typingTarget').innerHTML = [...phrase].map((c, i) => `<span class="${i >= v.length ? 'pending' : v[i] === c ? 'typed-good' : 'typed-bad'}">${esc(c)}</span>`).join(''); status(`${v.length}/${phrase.length} characters`); }
        function finish() {
            if (done || !started)
                return;
            done = true;
            const v = input.value, correct = [...v].filter((c, i) => c === phrase[i]).length, acc = 100 * correct / phrase.length, wpm = Math.round(correct * 12 / Math.max(1, (performance.now() - started) / 1000));
            status(`${wpm} WPM · ${acc.toFixed(1)}% accuracy · Level ${level}`);
            input.disabled = true;
            $g('#finishTyping').disabled = true;
            if (acc >= 95) {
                saved();
                nextButton(advance);
            }
            else
                status(`Accuracy ${acc.toFixed(1)}% — restart to retry this level.`);
        }
        input.oninput = () => {
            if (!started)
                started = performance.now();
            draw();
            if (input.value === phrase)
                finish();
        };
        input.onpaste = e => e.preventDefault();
        $g('#finishTyping').onclick = finish;
        draw();
    }
    function quiz() {
        move = null;
        points = [0, 0];
        turn = 0;
        questionCount = 0;
        let answered = false;
        ui('Choose computer or local two-player mode. Play five questions per round, with harder questions and less time as levels increase.', `<label>Mode<select id="quizMode"><option value="computer">Player vs Computer</option><option value="local">Local Player vs Player</option></select></label><div class="quiz-score" id="quizScore"></div><h3 id="quizPrompt"></h3><div class="quiz-answers"></div><div id="quizNext"></div>`);
        $g('#quizMode').value = mode;
        $g('#quizMode').onchange = e => { mode = e.target.value; clearTimeout(clock); quiz(); };
        let pool = quizBank.filter(q => q[3] === Math.min(3, 1 + Math.floor((level - 1) / 2)));
        pool = [...pool].sort(() => Math.random() - .5);
        function ask() {
            if (!active)
                return;
            clearTimeout(clock);
            answered = false;
            const q = pool[questionCount % pool.length], seconds = Math.max(5, 15 - level);
            $g('#quizPrompt').textContent = q[0];
            $g('#quizScore').textContent = `Player 1: ${points[0]}  ·  ${mode === 'local' ? 'Player 2' : 'Computer'}: ${points[1]} · Round ${questionCount + 1}/5`;
            $g('#quizNext').innerHTML = '';
            status(`${mode === 'local' ? 'Player ' + (turn + 1) : 'Your turn'} · ${seconds} seconds`);
            $g('.quiz-answers').innerHTML = q[1].map((x, i) => `<button data-choice="${i}">${esc(x)}</button>`).join('');
            const choose = i => {
                if (answered || !active)
                    return;
                answered = true;
                clearTimeout(clock);
                if (i === q[2]) {
                    points[turn]++;
                    tone(750);
                }
                [...$g('.quiz-answers').children].forEach((b, j) => {
                    b.disabled = true;
                    if (j === q[2])
                        b.classList.add('correct');
                    if (j === i && i !== q[2])
                        b.classList.add('incorrect');
                });
                if (mode === 'computer' && Math.random() < Math.min(.9, .4 + level * .04))
                    points[1]++;
                if (mode === 'local' && turn === 0) {
                    turn = 1; // separate question for second player, no exposed answer reuse
                    pool.push(pool.shift());
                }
                else {
                    turn = 0;
                    questionCount++;
                }
                status(i === q[2] ? 'Correct!' : i < 0 ? 'Time is up.' : 'Incorrect. Correct answer highlighted.');
                $g('#quizNext').innerHTML = '<button class="gold">Continue →</button>';
                $g('#quizNext button').onclick = () => {
                    if (questionCount >= 5) {
                        status(`Round complete · Player 1 ${points[0]} — ${mode === 'local' ? 'Player 2' : 'Computer'} ${points[1]}`);
                        $g('#quizNext').innerHTML = '';
                        $g('.quiz-answers').innerHTML = '';
                        $g('#quizPrompt').textContent = 'Round results';
                        if (points[0] >= 3 || (mode === 'local' && points[1] >= 3)) {
                            saved();
                            nextButton(advance);
                        }
                        else
                            status('Round complete · score ' + points.join(' – ') + ' · Get at least 3 correct to advance. Restart level to retry.');
                    }
                    else
                        ask();
                };
            };
            $g('.quiz-answers').onclick = e => {
                const b = e.target.closest('[data-choice]');
                if (b)
                    choose(+b.dataset.choice);
            };
            const deadline = performance.now() + seconds * 1000;
            function countdown() {
                if (answered || !active)
                    return;
                const left = Math.max(0, Math.ceil((deadline - performance.now()) / 1000));
                status(`${mode === 'local' ? 'Player ' + (turn + 1) : 'Your turn'} · ${left} seconds`);
                if (!left)
                    choose(-1);
                else
                    clock = setTimeout(countdown, 200);
            }
            countdown();
        }
        ask();
    }
    function round() {
        if (!active)
            return;
        clearTimeout(clock);
        cancelAnimationFrame(frame);
        if (id === 'maze')
            maze();
        else if (id === 'typing')
            typing();
        else
            quiz();
    }
    function key(e) {
        const dirs = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] };
        if (move && dirs[e.key] && !/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) {
            e.preventDefault();
            move(...dirs[e.key]);
        }
    }
    window.addEventListener('keydown', key);
    round();
    return () => {
        active = false;
        clearTimeout(clock);
        cancelAnimationFrame(frame);
        window.removeEventListener('keydown', key);
        if (audio)
            audio.close().catch(() => { });
    };
};
