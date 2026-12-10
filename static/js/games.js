/* Original browser games and score callbacks. */
'use strict';
// Games run entirely locally. Each returns a cleanup function for route changes.
window.startGame = function (id, stage) {
    let active = true, timers = [], raf = 0, off = [], sound = false, audio = null;
    const tone = (freq = 520) => {
        if (!sound)
            return;
        try {
            const AC = window.AudioContext || window.webkitAudioContext;
            if (!AC)
                return;
            audio = audio || new AC();
            if (audio.state === 'suspended')
                audio.resume().catch(() => { });
            const o = audio.createOscillator(), g = audio.createGain(), t = audio.currentTime;
            o.type = 'sine';
            o.frequency.value = freq;
            g.gain.setValueAtTime(.045, t);
            g.gain.exponentialRampToValueAtTime(.001, t + .15);
            o.connect(g);
            g.connect(audio.destination);
            o.start(t);
            o.stop(t + .16);
        }
        catch (_) { }
    };
    const later = (fn, ms) => {
        const t = setTimeout(() => {
            if (active)
                fn();
        }, ms);
        timers.push(t);
        return t;
    };
    const listen = (el, event, fn, opts) => { el.addEventListener(event, fn, opts); off.push(() => el.removeEventListener(event, fn, opts)); };
    const score = n => {
        if (active) {
            tone(880);
            saveScore(id, n);
        }
    };
    const q = s => stage.querySelector(s);
    const status = t => {
        const el = q('.game-meta');
        if (el)
            el.textContent = t;
        if (/correct!|checkmate|complete|pocketed/i.test(t))
            tone(660);
    };
    let chessRevision = 0;
    const reset = () => {
        if (audio) {
            audio.close().catch(() => { });
            audio = null;
        }
        active = false;
        timers.forEach(clearTimeout);
        cancelAnimationFrame(raf);
        off.forEach(f => f());
        const stop = window.startGame(id, stage);
        off = [stop];
    };
    const ui = (instructions, body) => {
        stage.innerHTML = `<p>${instructions}</p><div class="game-meta" role="status" aria-live="polite">Ready</div>${body}<div class="game-controls"><button id="restartGame">Restart game</button><button id="gameSound" aria-pressed="false">Sound off ♪</button></div>`;
        q('#restartGame').onclick = reset;
        q('#gameSound').onclick = () => {
            sound = !sound;
            q('#gameSound').textContent = sound ? 'Sound on ♪' : 'Sound off ♪';
            q('#gameSound').setAttribute('aria-pressed', String(sound));
            if (sound)
                tone();
        };
    };
    if (id === 'reaction') {
        ui('Click to start, wait for green, then tap. Do not click early.', '<button class="reaction" id="reactionButton">Start test</button>');
        let state = 'ready', start = 0, t;
        q('#reactionButton').onclick = () => {
            const b = q('#reactionButton');
            if (state === 'ready' || state === 'done') {
                state = 'wait';
                b.className = 'reaction wait';
                b.textContent = 'Wait…';
                status('Wait for green');
                t = later(() => { state = 'go'; b.className = 'reaction go'; b.textContent = 'TAP NOW'; start = performance.now(); }, 1300 + Math.random() * 2200);
            }
            else if (state === 'wait') {
                clearTimeout(t);
                state = 'done';
                b.className = 'reaction';
                b.textContent = 'Too early — try again';
                status('False start');
            }
            else if (state === 'go') {
                const ms = Math.round(performance.now() - start);
                state = 'done';
                b.className = 'reaction';
                b.textContent = ms + ' ms — try again';
                status('Reaction time: ' + ms + ' ms');
                score(Math.max(10, 500 - ms));
            }
        };
    }
    else if (id === 'quiz') {
        const questions = [['Which language styles web pages?', ['Python', 'CSS', 'SQL', 'C'], 1], ['What does CPU stand for?', ['Central Processing Unit', 'Computer Power Utility', 'Core Program Unit', 'Control Pixel Unit'], 0], ['Which structure follows FIFO?', ['Stack', 'Tree', 'Queue', 'Set'], 2], ['What does HTTPS add to HTTP?', ['Compression', 'Encryption in transit', 'A database', 'Offline storage'], 1], ['Which sensor measures acceleration?', ['Microphone', 'GPS', 'Thermometer', 'Accelerometer'], 3]];
        let i = 0, correct = 0;
        ui('Five questions, ten seconds each. Choose the best answer.', '<h3 id="quizQuestion"></h3><div class="quiz-answers"></div>');
        let timer;
        function next() {
            clearTimeout(timer);
            if (i === questions.length) {
                q('#quizQuestion').textContent = `Complete! ${correct}/${questions.length} correct`;
                q('.quiz-answers').innerHTML = '';
                status(correct * 100 + ' XP');
                score(correct * 100);
                return;
            }
            const [text, opts, answer] = questions[i];
            q('#quizQuestion').textContent = text;
            status(`Question ${i + 1} / ${questions.length} · 10 seconds`);
            q('.quiz-answers').innerHTML = opts.map((x, j) => `<button data-choice="${j}">${x}</button>`).join('');
            let finished = false;
            function choose(j) {
                if (finished || !active)
                    return;
                finished = true;
                clearTimeout(timer);
                if (j === answer)
                    correct++;
                [...q('.quiz-answers').children].forEach((b, k) => {
                    b.disabled = true;
                    if (k === answer)
                        b.classList.add('correct');
                    else if (k === j)
                        b.classList.add('incorrect');
                });
                status(j === answer ? 'Correct!' : j === -1 ? 'Time up!' : 'Not quite');
                i++;
                later(next, 650);
            }
            q('.quiz-answers').onclick = e => {
                const b = e.target.closest('[data-choice]');
                if (b)
                    choose(+b.dataset.choice);
            };
            timer = later(() => choose(-1), 10000);
        }
        next();
    }
    else if (id === 'typing') {
        const phrase = 'Innovation begins with curiosity. Build, test, learn, and make tomorrow happen.';
        ui('Type the passage exactly. The timer starts with your first keystroke.', `<div class="typing-text">${phrase}</div><label>Type here<textarea id="typingInput" rows="4" spellcheck="false" autocomplete="off" autocapitalize="off" maxlength="${phrase.length}"></textarea></label><button id="typingFinish" class="gold">Finish</button>`);
        let start = 0, done = false;
        const input = q('#typingInput');
        function finish() {
            if (done || !start)
                return;
            done = true;
            input.disabled = true;
            q('#typingFinish').disabled = true;
            const v = input.value, seconds = Math.max(1, (performance.now() - start) / 1000), correct = [...v].filter((c, i) => c === phrase[i]).length, accuracy = Math.round(100 * correct / Math.max(v.length, 1)), wpm = Math.round(correct / 5 * 60 / seconds);
            status(`${wpm} WPM · ${accuracy}% accuracy · ${correct}/${phrase.length} characters`);
            score(Math.min(500, wpm * 5) * correct / phrase.length);
        }
        input.oninput = () => {
            if (!start)
                start = performance.now();
            status(input.value.length + '/' + phrase.length + ' characters');
            if (input.value === phrase)
                finish();
        };
        q('#typingFinish').onclick = finish;
    }
    else if (id === 'maze') {
        const grid = ['###########', '#S#.......#', '#.#.#####.#', '#...#.....#', '###.#.###.#', '#...#.#...#', '#.###.#.###', '#.....#...#', '#.#######.#', '#........E#', '###########'];
        let x = 1, y = 1, moves = 0, won = false;
        ui('Guide your robot to the gold exit using arrow keys or the on-screen controls.', '<canvas id="mazeCanvas" width="440" height="440" aria-label="Robot maze"></canvas><div class="game-controls"><button data-dir="0,-1">↑</button><br><button data-dir="-1,0">←</button><button data-dir="0,1">↓</button><button data-dir="1,0">→</button></div>');
        const ctx = q('#mazeCanvas').getContext('2d');
        function draw() {
            ctx.fillStyle = '#080e16';
            ctx.fillRect(0, 0, 440, 440);
            grid.forEach((r, j) => [...r].forEach((c, i) => {
                if (c === '#') {
                    ctx.fillStyle = '#243447';
                    ctx.fillRect(i * 40 + 2, j * 40 + 2, 36, 36);
                }
                if (c === 'E') {
                    ctx.fillStyle = '#e7c77d';
                    ctx.fillRect(i * 40 + 8, j * 40 + 8, 24, 24);
                }
            }));
            ctx.fillStyle = '#81e9e2';
            ctx.beginPath();
            ctx.roundRect(x * 40 + 7, y * 40 + 7, 26, 26, 7);
            ctx.fill();
            ctx.fillStyle = '#10202b';
            ctx.fillRect(x * 40 + 13, y * 40 + 14, 5, 5);
            ctx.fillRect(x * 40 + 22, y * 40 + 14, 5, 5);
        }
        function move(dx, dy) {
            if (won)
                return;
            let xx = x + dx, yy = y + dy;
            if (!grid[yy] || !grid[yy][xx] || grid[yy][xx] === '#')
                return;
            x = xx;
            y = yy;
            moves++;
            draw();
            status('Moves: ' + moves);
            if (grid[y][x] === 'E') {
                won = true;
                status('Exit reached! ' + moves + ' moves');
                score(Math.max(100, 500 - moves * 5));
            }
        }
        stage.querySelectorAll('[data-dir]').forEach(b => b.onclick = () => move(...b.dataset.dir.split(',').map(Number)));
        listen(window, 'keydown', e => {
            const dirs = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] };
            if (dirs[e.key] && !/INPUT|TEXTAREA/.test(e.target.tagName)) {
                e.preventDefault();
                move(...dirs[e.key]);
            }
        });
        draw();
    }
    else if (id === 'chess') {
        // Local chess practice with check, checkmate, stalemate and automatic queen promotion.
        // Castling, en passant, and draw claims are deliberately outside this practice variant.
        ui('Choose local two-player or a computer opponent. Standard moves, check and checkmate; pawns promote to queens. Castling and en passant are not included.', '<label>Mode<select id="chessMode"><option value="local">Local player vs player</option><option value="computer">Player vs computer</option></select></label><div class="chessboard" role="group" aria-label="Chess board"></div>');
        let board = [...'rnbqkbnrpppppppp................................PPPPPPPPRNBQKBNR'], turn = 'w', selected = -1, finished = false;
        const chars = { K: '♔', Q: '♕', R: '♖', B: '♗', N: '♘', P: '♙', k: '♚', q: '♛', r: '♜', b: '♝', n: '♞', p: '♟' };
        const side = p => p === '.' ? '' : p === p.toUpperCase() ? 'w' : 'b';
        const enemy = s => s === 'w' ? 'b' : 'w';
        function pseudo(b, a, z, attack = false) {
            if (a === z || b[a] === '.')
                return false;
            const p = b[a], s = side(p), type = p.toLowerCase(), dx = z % 8 - a % 8, dy = Math.floor(z / 8) - Math.floor(a / 8), ax = Math.abs(dx), ay = Math.abs(dy);
            if (!attack && side(b[z]) === s)
                return false;
            if (type === 'p') {
                const d = s === 'w' ? -1 : 1;
                if (attack)
                    return ax === 1 && dy === d;
                if (ax === 1 && dy === d && side(b[z]) === enemy(s))
                    return true;
                return dx === 0 && b[z] === '.' && (dy === d || (dy === 2 * d && Math.floor(a / 8) === (s === 'w' ? 6 : 1) && b[a + d * 8] === '.'));
            }
            if (type === 'n')
                return ax * ay === 2;
            if (type === 'k')
                return Math.max(ax, ay) === 1;
            if (!((type === 'q' && (dx === 0 || dy === 0 || ax === ay)) || (type === 'r' && (dx === 0 || dy === 0)) || (type === 'b' && ax === ay)))
                return false;
            const step = Math.sign(dx) + 8 * Math.sign(dy);
            for (let j = a + step; j !== z; j += step)
                if (b[j] !== '.')
                    return false;
            return true;
        }
        function checked(b, s) { const k = b.indexOf(s === 'w' ? 'K' : 'k'); return k < 0 || b.some((p, i) => side(p) === enemy(s) && pseudo(b, i, k, true)); }
        function legal(b, a, z, s) {
            if (side(b[a]) !== s || b[z].toLowerCase() === 'k' || !pseudo(b, a, z))
                return false;
            const next = b.slice();
            next[z] = next[a];
            next[a] = '.';
            return !checked(next, s);
        }
        function render() {
            q('.chessboard').innerHTML = board.map((p, i) => `<button aria-label="${'abcdefgh'[i % 8]}${8 - Math.floor(i / 8)} ${chars[p] || 'empty'}" data-square="${i}" class="${(i % 8 + Math.floor(i / 8)) % 2 ? 'dark' : ''} ${i === selected ? 'selected' : ''} ${selected >= 0 && legal(board, selected, i, turn) ? 'legal' : ''}">${chars[p] || ''}</button>`).join('');
            if (!finished)
                status((turn === 'w' ? 'White' : 'Black') + ' to move' + (checked(board, turn) ? ' · Check!' : ''));
        }
        function playSquare(i, computer = false) {
            if (finished || (!computer && q('#chessMode')?.value === 'computer' && turn === 'b'))
                return;
            if (side(board[i]) === turn) {
                selected = i === selected ? -1 : i;
                render();
                return;
            }
            if (selected < 0 || !legal(board, selected, i, turn))
                return;
            board[i] = board[selected];
            board[selected] = '.';
            tone(440);
            if (board[i] === 'P' && i < 8)
                board[i] = 'Q';
            if (board[i] === 'p' && i >= 56)
                board[i] = 'q';
            selected = -1;
            turn = enemy(turn);
            const any = board.some((p, a) => side(p) === turn && board.some((_, z) => legal(board, a, z, turn)));
            if (!any) {
                finished = true;
                status(checked(board, turn) ? (turn === 'w' ? 'Black' : 'White') + ' wins by checkmate!' : 'Stalemate — draw');
                score(checked(board, turn) ? 500 : 250);
            }
            render();
            if (!finished && turn === 'b' && q('#chessMode')?.value === 'computer') {
                const revision = chessRevision;
                later(() => {
                    if (revision !== chessRevision || finished || turn !== 'b' || q('#chessMode')?.value !== 'computer')
                        return;
                    const options = [];
                    board.forEach((p, a) => {
                        if (side(p) === 'b')
                            board.forEach((_, z) => {
                                if (legal(board, a, z, 'b'))
                                    options.push([a, z, ({ p: 1, n: 3, b: 3, r: 5, q: 9 }[board[z].toLowerCase()] || 0) + Math.random()]);
                            });
                    });
                    options.sort((a, b) => b[2] - a[2]);
                    if (options.length) {
                        selected = options[0][0];
                        playSquare(options[0][1], true);
                    }
                }, 450);
            }
        }
        q('.chessboard').onclick = e => {
            const b = e.target.closest('[data-square]');
            if (b)
                playSquare(+b.dataset.square);
        };
        q('#chessMode').onchange = () => { chessRevision++; board = [...'rnbqkbnrpppppppp................................PPPPPPPPRNBQKBNR']; turn = 'w'; selected = -1; finished = false; render(); };
        render();
    }
    else if (id === 'carrom') {
        ui('Drag from the striker toward your target and release. Alternate turns in local or computer mode; each pocket earns a point.', '<label>Mode<select id="carromMode"><option value="local">Local player vs player</option><option value="computer">Player vs computer</option></select></label><canvas id="carromCanvas" width="480" height="480" aria-label="Carrom board"></canvas>');
        const canvas = q('#carromCanvas'), ctx = canvas.getContext('2d');
        let shots = 0, pocketed = 0, aim = null, moving = false, ended = false, last = 0, turn = 0, points = [0, 0];
        const mode = () => q('#carromMode').value;
        const scoreLine = () => `Player 1 ${points[0]} · ${mode() === 'computer' ? 'Computer' : 'Player 2'} ${points[1]} · ${shots}/12 shots`;
        const holes = [[25, 25], [455, 25], [25, 455], [455, 455]], balls = [{ x: 240, y: 400, r: 13, vx: 0, vy: 0, striker: true }, ...Array.from({ length: 5 }, (_, i) => ({ x: 240 + Math.cos(i * 2 * Math.PI / 5) * 26, y: 235 + Math.sin(i * 2 * Math.PI / 5) * 26, r: 11, vx: 0, vy: 0 }))];
        function pos(e) { const r = canvas.getBoundingClientRect(); return [(e.clientX - r.left) * 480 / r.width, (e.clientY - r.top) * 480 / r.height]; }
        function draw() {
            ctx.fillStyle = '#bf9560';
            ctx.fillRect(0, 0, 480, 480);
            ctx.strokeStyle = '#533525';
            ctx.lineWidth = 4;
            ctx.strokeRect(23, 23, 434, 434);
            ctx.beginPath();
            ctx.arc(240, 240, 64, 0, Math.PI * 2);
            ctx.stroke();
            ctx.strokeRect(80, 385, 320, 30);
            for (const [x, y] of holes) {
                ctx.fillStyle = '#251b1d';
                ctx.beginPath();
                ctx.arc(x, y, 21, 0, Math.PI * 2);
                ctx.fill();
            }
            for (const b of balls) {
                if (b.gone)
                    continue;
                ctx.fillStyle = b.striker ? '#f5e7c7' : '#5b2638';
                ctx.beginPath();
                ctx.arc(b.x, b.y, b.r, 0, Math.PI * 2);
                ctx.fill();
                ctx.strokeStyle = '#f9e3b7';
                ctx.lineWidth = 2;
                ctx.stroke();
            }
            if (aim && !moving) {
                ctx.strokeStyle = '#fff';
                ctx.setLineDash([5, 5]);
                ctx.beginPath();
                ctx.moveTo(balls[0].x, balls[0].y);
                ctx.lineTo(...aim);
                ctx.stroke();
                ctx.setLineDash([]);
            }
        }
        function simulate(dt) {
            for (const b of balls) {
                if (b.gone)
                    continue;
                b.x += b.vx * dt;
                b.y += b.vy * dt;
                b.vx *= Math.pow(.985, dt);
                b.vy *= Math.pow(.985, dt);
                if (holes.some(([x, y]) => Math.hypot(b.x - x, b.y - y) < 24)) {
                    b.gone = true;
                    b.vx = b.vy = 0;
                    if (!b.striker) {
                        pocketed++;
                        points[turn]++;
                        tone(740);
                    }
                    continue;
                }
                for (const axis of ['x', 'y']) {
                    if (b[axis] < 18 + b.r) {
                        b[axis] = 18 + b.r;
                        b['v' + axis] = Math.abs(b['v' + axis]) * .8;
                    }
                    if (b[axis] > 462 - b.r) {
                        b[axis] = 462 - b.r;
                        b['v' + axis] = -Math.abs(b['v' + axis]) * .8;
                    }
                }
            }
            for (let i = 0; i < balls.length; i++)
                for (let j = i + 1; j < balls.length; j++) {
                    const a = balls[i], b = balls[j];
                    if (a.gone || b.gone)
                        continue;
                    let dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy), r = a.r + b.r;
                    if (d < r && d > .001) {
                        let nx = dx / d, ny = dy / d, over = (r - d) / 2;
                        a.x -= nx * over;
                        a.y -= ny * over;
                        b.x += nx * over;
                        b.y += ny * over;
                        let rel = (a.vx - b.vx) * nx + (a.vy - b.vy) * ny;
                        if (rel > 0) {
                            a.vx -= rel * nx;
                            a.vy -= rel * ny;
                            b.vx += rel * nx;
                            b.vy += rel * ny;
                        }
                    }
                }
            if (balls.every(b => b.gone || Math.hypot(b.vx, b.vy) < .12)) {
                moving = false;
                for (const b of balls)
                    b.vx = b.vy = 0;
                Object.assign(balls[0], { x: 240, y: 400, gone: false });
                status(scoreLine());
                if (pocketed === 5 || shots >= 12) {
                    ended = true;
                    status('Game complete · ' + scoreLine());
                    score(points[0] * 100);
                    status('Game complete · ' + scoreLine() + ' · ' + (points[0] === points[1] ? 'Draw' : points[0] > points[1] ? 'Player 1 wins' : mode() === 'computer' ? 'Computer wins' : 'Player 2 wins'));
                }
                else {
                    turn = 1 - turn;
                    status(scoreLine() + ' · ' + (turn === 0 ? 'Player 1' : mode() === 'computer' ? 'Computer' : 'Player 2') + ' turn');
                    if (turn === 1 && mode() === 'computer')
                        later(() => {
                            if (ended || moving || turn !== 1)
                                return;
                            const b = balls[0], target = balls.slice(1).filter(x => !x.gone).sort((a, c) => Math.hypot(a.x - b.x, a.y - b.y) - Math.hypot(c.x - b.x, c.y - b.y))[0];
                            if (!target)
                                return;
                            const dx = target.x - b.x + (Math.random() - .5) * 35, dy = target.y - b.y;
                            const d = Math.hypot(dx, dy);
                            b.vx = dx / d * 11;
                            b.vy = dy / d * 11;
                            shots++;
                            moving = true;
                        }, 550);
                }
            }
        }
        function tick(t) {
            if (!active)
                return;
            const dt = Math.min(2, (t - (last || t)) / 16.667);
            last = t;
            if (moving) {
                const sub = Math.max(1, Math.ceil(dt * 3));
                for (let i = 0; i < sub && moving; i++)
                    simulate(dt / sub);
            }
            draw();
            raf = requestAnimationFrame(tick);
        }
        listen(canvas, 'pointerdown', e => {
            if (moving || ended || (turn === 1 && mode() === 'computer'))
                return;
            const p = pos(e);
            if (Math.hypot(p[0] - balls[0].x, p[1] - balls[0].y) > 45)
                return;
            canvas.setPointerCapture(e.pointerId);
            aim = p;
        });
        listen(canvas, 'pointermove', e => {
            if (aim)
                aim = pos(e);
        });
        listen(canvas, 'pointercancel', () => aim = null);
        listen(canvas, 'pointerup', e => {
            if (!aim || moving)
                return;
            const [x, y] = pos(e), b = balls[0], dx = x - b.x, dy = y - b.y, d = Math.hypot(dx, dy);
            aim = null;
            if (d < 8)
                return;
            const speed = Math.min(12, d * .055);
            b.vx = dx / d * speed;
            b.vy = dy / d * speed;
            shots++;
            q('#carromMode').disabled = true;
            tone(320);
            moving = true;
        });
        q('#carromMode').onchange = () => {
            if (shots) {
                q('#carromMode').disabled = true;
                return;
            }
            status(scoreLine());
        };
        status(scoreLine());
        raf = requestAnimationFrame(tick);
    }
    return () => {
        active = false;
        timers.forEach(clearTimeout);
        cancelAnimationFrame(raf);
        off.forEach(f => f());
        if (audio)
            audio.close().catch(() => { });
    };
};
