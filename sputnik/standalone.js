/* 라이카 로그 — claude.ai 밖(GitHub Pages)에서 돌리기 위한 연결부.
   - 상영작: films.json
   - AI: Gemini (키는 이 브라우저의 localStorage 에만 저장. 키 입력 · 연결 시험: 주소 끝 #key, 또는 맨 위 SPUTNIK 글자 5번 탭)
   - 기록지 번호 · 스탬프: 이 기기의 localStorage
   - 저장: 아이패드 공유 시트(프린트 · 이미지 저장), 안 되면 파일 다운로드 */
(function () {
  window.SPUTNIK_VER = 'v12';
  const KEY = 'sputnik-gemini-key';
  const MODEL = 'gemini-2.5-flash';
  const store = 'sputnik:';
  const ask = window.prompt.bind(window); // 본문 스크립트가 prompt 라는 이름을 덮어쓰므로 미리 잡아 둠

  const getKey = () => { try { return localStorage.getItem(KEY) || ''; } catch (e) { return ''; } };
  const setKey = v => { try { v ? localStorage.setItem(KEY, v) : localStorage.removeItem(KEY); } catch (e) {} };
  function askKey() {
    const v = ask('Gemini API 키를 입력해 주세요.\n이 아이패드의 브라우저에만 저장돼요.', '');
    if (v && v.trim()) setKey(v.trim());
    return getKey();
  }
  function checkHash() {
    if (location.hash === '#key') {
      history.replaceState(null, '', location.pathname + location.search);
      setTimeout(() => keyMenu(), 300);
    }
  }
  window.addEventListener('hashchange', checkHash);
  checkHash();

  const read = p => { try { const v = localStorage.getItem(store + p); return v ? JSON.parse(v) : undefined; } catch (e) { return undefined; } };
  const write = (p, v) => { try { localStorage.setItem(store + p, JSON.stringify(v)); } catch (e) {} };

  const db = {
    doc(path) {
      return {
        get: async () => { const v = read(path); return { exists: v !== undefined, data: () => v }; },
        set: async d => write(path, d),
        update: async d => write(path, Object.assign(read(path) || {}, d)),
      };
    },
    collection(name) {
      return {
        onSnapshot(fn, err) {
          if (name !== 'films') return () => {};
          fetch('films.json', { cache: 'no-cache' })
            .then(r => { if (!r.ok) throw new Error('films.json ' + r.status); return r.json(); })
            .then(list => fn({ docs: list.map(({ id, ...d }) => ({ id, data: () => d })) }))
            .catch(e => err && err(e));
          return () => {};
        },
      };
    },
  };

  const b64 = blob => new Promise((res, rej) => {
    const fr = new FileReader();
    fr.onload = () => res(String(fr.result).split(',')[1]);
    fr.onerror = rej;
    fr.readAsDataURL(blob);
  });

  // 모델 순서: 마지막으로 성공한 모델 → 목록 순. 없는 모델(404) · 붐빔(503/500) · 한도(429)면 다음 모델로.
  // AQ. 키가 헤더 방식에서 401 이면 ?key= 방식으로 한 번 더.
  const MODELS = ['gemini-flash-latest', 'gemini-2.5-flash', 'gemini-flash-lite-latest', 'gemini-2.5-flash-lite', 'gemini-2.0-flash'];
  const GOOD = 'sputnik-gemini-model';
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const reasonOf = t => { try { const e = JSON.parse(t).error || {}; const d = (e.details || []).find(x => x.reason); return { status: e.code, reason: (d && d.reason) || e.status || '', msg: e.message || '' }; } catch (_) { return { reason: '', msg: String(t).slice(0, 120) }; } };
  const PER_TRY = 20000, TOTAL = 55000;   // 한 번 요청은 20초, 전체는 55초까지만 기다린다
  async function post(url, headers, body, ms) {
    const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), ms);
    try { return await fetch(url, { method: 'POST', headers, body, signal: ctl.signal }); }
    catch (e) { if (e && e.name === 'AbortError') return { timeout: true }; throw { code: 'network', detail: '인터넷 연결 실패' }; }
    finally { clearTimeout(t); }
  }
  async function gen(key, payload) {
    let good = ''; try { good = localStorage.getItem(GOOD) || ''; } catch (_) {}
    const order = good && MODELS.includes(good) ? [good, ...MODELS.filter(m => m !== good)] : MODELS;
    const start = Date.now();
    let last = null, how = 'header';
    for (const model of order) {
      let think = true;   // 생각 단계를 끄면 훨씬 빨리 답한다. 모델이 그 설정을 모르면 빼고 다시
      for (let attempt = 0; attempt < 4; attempt++) {
        const left = TOTAL - (Date.now() - start);
        if (left < 3000) throw { code: 'slow', detail: `응답 시간 초과 (${Math.round((Date.now() - start) / 1000)}초) [${model}]` };
        const url = `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent` + (how === 'query' ? '?key=' + encodeURIComponent(key) : '');
        const headers = { 'Content-Type': 'application/json' };
        if (how === 'header') headers['x-goog-api-key'] = key;
        const gc = Object.assign({}, payload.generationConfig || {}, think ? { thinkingConfig: { thinkingBudget: 0 } } : {});
        const r = await post(url, headers, JSON.stringify(Object.assign({}, payload, { generationConfig: gc })), Math.min(PER_TRY, left));
        if (r.timeout) { last = { http: 'timeout', model, reason: 'TIMEOUT', msg: '응답이 너무 늦음' }; break; }   // 다음 모델로
        if (r.ok) { try { localStorage.setItem(GOOD, model); } catch (_) {} return { data: await r.json(), model }; }
        const info = reasonOf(await r.text());
        last = { http: r.status, model, ...info };
        if (r.status === 400 && think && info.reason !== 'API_KEY_INVALID') { think = false; continue; }   // 이 모델이 설정을 모르면 빼고 다시
        if (r.status === 401 && how === 'header') { how = 'query'; continue; }   // AQ. 키
        if ((r.status === 503 || r.status === 500) && attempt === 0) { await sleep(1500); continue; } // 붐빔: 잠깐 뒤 한 번 더
        break;
      }
      if (!['timeout', 400, 404, 429, 500, 503].includes(last.http) || last.reason === 'API_KEY_INVALID') break;   // 키 · 권한 문제는 모델을 바꿔도 같음
    }
    const detail = `${last.http} ${last.reason}${last.msg ? ' · ' + last.msg.slice(0, 80) : ''} [${last.model}]`;
    if (last.reason === 'API_KEY_INVALID') { setKey(''); throw { code: 'bad_key', detail }; }
    if (last.reason === 'ACCESS_TOKEN_TYPE_UNSUPPORTED') throw { code: 'aq_key', detail };
    if (last.http === 'timeout') throw { code: 'slow', detail };
    if (last.http === 429) throw { code: 'rate_limited', detail };
    if (last.http === 503 || last.http === 500) throw { code: 'busy', detail };
    if (last.http === 403) throw { code: 'forbidden', detail };
    throw { code: 'gemini', detail };
  }

  const sample = {
    async json(text, opts = {}) {
      const key = getKey() || askKey();
      if (!key) throw { code: 'no_key' };
      const parts = [];
      for (const im of opts.images || []) parts.push({ inline_data: { mime_type: im.type || 'image/png', data: await b64(im) } });
      parts.push({ text });
      const { data } = await gen(key, { contents: [{ parts }], generationConfig: { temperature: 0.4, response_mime_type: 'application/json' } });
      const out = data?.candidates?.[0]?.content?.parts?.map(p => p.text || '').join('') || '';
      const m = out.match(/\{[\s\S]*\}/);
      if (!m) throw { code: 'gemini', detail: '응답 형식 오류 · ' + (data?.candidates?.[0]?.finishReason || data?.promptFeedback?.blockReason || '빈 응답') };
      return JSON.parse(m[0]);
    },
  };

  // 연결 시험: 주소 끝 #key, 또는 화면 맨 위 'LAIKA LOG' 글자를 빠르게 5번 누르기
  async function keyMenu() {
    const cur = getKey();
    const v = ask((cur ? `지금 키: ${cur.slice(0, 4)}…${cur.slice(-4)}\n새 키를 붙여 넣거나, 비워 두고 확인을 누르면 지금 키로 연결을 시험해요.` : 'Gemini API 키를 입력해 주세요.\n이 아이패드의 브라우저에만 저장돼요.'), '');
    if (v === null) return;
    if (v.trim()) setKey(v.trim());
    const key = getKey(); if (!key) return;
    try {
      const t0 = Date.now(); const { model } = await gen(key, { contents: [{ parts: [{ text: 'OK 라고만 답해' }] }] });
      alert(`연결 성공 ✓\n모델: ${model}\n응답 시간: ${((Date.now() - t0) / 1000).toFixed(1)}초\n버전: ${window.SPUTNIK_VER}`);
    } catch (e) {
      alert('연결 실패 (' + window.SPUTNIK_VER + ')\n' + (e.detail || e.code || e) + (e.code === 'aq_key' ? '\n\nAQ. 로 시작하는 키가 이 방식에서 거절됐어요. Google Cloud 콘솔에서 AIza 로 시작하는 키를 새로 만들어 넣어 주세요.' : ''));
    }
  }
  let taps = [];
  document.addEventListener('click', e => {
    if (!e.target.closest || !e.target.closest('.top .brand')) return;
    const t = Date.now(); taps = taps.filter(x => t - x < 2500); taps.push(t);
    if (taps.length >= 5) { taps = []; keyMenu(); }
  });

  const downloads = {
    async save({ filename, data }) {
      const file = new File([data], filename, { type: data.type || 'image/png' });
      if (navigator.canShare && navigator.canShare({ files: [file] })) {
        try { await navigator.share({ files: [file] }); return {}; }
        catch (e) { if (e && e.name === 'AbortError') return {}; }
      }
      const a = document.createElement('a');
      a.href = URL.createObjectURL(file); a.download = filename;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 60000);
      return {};
    },
  };

  const user = { id: async () => 'local', canEdit: async () => false };

  const caps = { db, sample, downloads, user };
  window.claude = { use: async n => caps[n] || null };
})();
