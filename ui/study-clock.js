(() => {
    const box = document.querySelector('.gdg-clock');
    if (!box) return;
    const button = box.querySelector('button'), assistance = box.querySelector('select');
    const status = box.querySelector('small'), output = box.querySelector('output');
    const token = box.querySelector('[name=csrfmiddlewaretoken]').value;
    const owner = Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
    let state = 'paused', seconds = 0, stamp = Date.now(), active = false;
    const draw = () => {
        const n = seconds + (state === 'running' ? Math.min(45, Math.floor((Date.now()-stamp)/1000)) : 0);
        output.textContent = [Math.floor(n/60), n%60].map(x => String(x).padStart(2,'0')).join(':');
    };
    let queue = Promise.resolve();
    function send(action) {
        const value = assistance.value;
        queue = queue.then(async () => {
            const body = new URLSearchParams({owner, action, assistance:value, active:active?'1':'0'});
            active = false;
            const response = await fetch('/study-clock/'+box.dataset.problem+'/', {
                method:'POST', headers:{'X-CSRFToken':token}, body, keepalive:true
            });
            if (!response.ok) throw Error();
            const data = await response.json();
            state = data.state;
            seconds = data.seconds;
            stamp = Date.now();
            assistance.value = data.assistance;
            button.hidden = state === 'done';
            button.textContent = state === 'paused' ? 'Tiếp tục' : 'Tạm dừng';
            status.textContent = {done:'Đã đạt trọn điểm', paused:'Đã dừng. Bạn còn làm bài này không?',
                waiting:'Đang chấm, đồng hồ tạm dừng', running:'Tự dừng sau 15 phút không tương tác.'}[state];
            draw();
        }).catch(() => {
            state = 'paused';
            button.hidden = false;
            button.textContent = 'Kết nối lại';
            status.textContent = 'Chưa đồng bộ được. Vui lòng kiểm tra lại.';
        });
    }
    for (const event of ['keydown','pointerdown','scroll','pointermove'])
        document.addEventListener(event, () => { active = true; }, {passive:true});
    button.onclick = () => send(state === 'paused' ? 'start' : 'pause');
    assistance.onchange = () => send('help');
    setInterval(draw,1000);
    setInterval(() => { if (['running','waiting'].includes(state)) send('pulse'); },15000);
    window.addEventListener('pagehide', () => send('leave'));
    window.addEventListener('pageshow', e => { if (e.persisted) send('start'); });
    if (document.hidden) {
        const begin = () => {
            if (!document.hidden) {
                document.removeEventListener('visibilitychange', begin);
                send('start');
            }
        };
        document.addEventListener('visibilitychange', begin);
    } else send('start');
})();
