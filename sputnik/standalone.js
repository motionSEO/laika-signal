/* 스푸트니크 — claude.ai 밖(GitHub Pages)에서 돌리기 위한 연결부.
   - 상영작: films.json
   - AI: Gemini (키는 이 브라우저의 localStorage 에만 저장, 주소 끝에 #key 를 붙여 열면 다시 입력)
   - 기록지 번호 · 스탬프: 이 기기의 localStorage
   - 저장: 아이패드 공유 시트(프린트 · 이미지 저장), 안 되면 파일 다운로드 */
(function () {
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
      askKey();
      history.replaceState(null, '', location.pathname + location.search);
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

  const sample = {
    async json(text, opts = {}) {
      const key = getKey() || askKey();
      if (!key) throw { code: 'no_key' };
      const parts = [];
      for (const im of opts.images || []) parts.push({ inline_data: { mime_type: im.type || 'image/png', data: await b64(im) } });
      parts.push({ text });
      const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${MODEL}:generateContent`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'x-goog-api-key': key },
        body: JSON.stringify({ contents: [{ parts }], generationConfig: { temperature: 0.4, response_mime_type: 'application/json' } }),
      });
      if (r.status === 429) throw { code: 'rate_limited' };
      if (r.status === 400 || r.status === 401 || r.status === 403) {
        const t = await r.text();
        if (/API_KEY|api key|PERMISSION/i.test(t)) { setKey(''); throw { code: 'bad_key' }; }
        throw new Error('Gemini ' + r.status + ' ' + t.slice(0, 200));
      }
      if (!r.ok) throw new Error('Gemini ' + r.status);
      const data = await r.json();
      const out = data?.candidates?.[0]?.content?.parts?.map(p => p.text || '').join('') || '';
      const m = out.match(/\{[\s\S]*\}/);
      return m ? JSON.parse(m[0]) : null;
    },
  };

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
